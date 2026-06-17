"""PDF インポート API。

アップロード → ローカル保存(sha256 で重複検知) → Claude 抽出 →
Transaction / Holding 登録 → ルールベースのカテゴリ自動付与。
"""
from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Account, Holding, ImportStatus, PdfImport, Transaction
from ..schemas import ImportOut
from ..services import pdf_extractor
from ..services.categorizer import categorize_transaction, ensure_default_categories

router = APIRouter(prefix="/api/imports", tags=["imports"])


@router.get("", response_model=list[ImportOut])
def list_imports(
    account_id: int | None = None, db: Session = Depends(get_db)
) -> list[PdfImport]:
    query = db.query(PdfImport)
    if account_id is not None:
        query = query.filter(PdfImport.account_id == account_id)
    return query.order_by(PdfImport.uploaded_at.desc()).all()


@router.post("", response_model=ImportOut, status_code=201)
async def upload_pdf(
    account_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> PdfImport:
    settings = get_settings()
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(404, "口座が見つかりません。")

    content = await file.read()
    if not content:
        raise HTTPException(400, "空のファイルです。")
    if not (content[:5] == b"%PDF-"):
        raise HTTPException(400, "PDF ファイルではありません。")

    sha256 = hashlib.sha256(content).hexdigest()

    # 重複検知
    existing = db.query(PdfImport).filter(PdfImport.sha256 == sha256).first()
    if existing is not None:
        raise HTTPException(
            409,
            f"この PDF は既にインポート済みです (import #{existing.id})。",
        )

    # ローカル保存
    settings.ensure_dirs()
    pdf_path = settings.pdf_dir / f"{sha256}.pdf"
    if not pdf_path.exists():
        pdf_path.write_bytes(content)

    record = PdfImport(
        account_id=account_id,
        filename=file.filename or "statement.pdf",
        sha256=sha256,
        status=ImportStatus.processing,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    # 同期抽出(シングルユーザー前提。大量明細でも数十秒程度)
    try:
        result = pdf_extractor.extract_from_pdf(
            content, account.type, default_currency=account.currency
        )
    except pdf_extractor.ExtractionError as e:
        record.status = ImportStatus.failed
        record.error = str(e)
        db.commit()
        db.refresh(record)
        raise HTTPException(502, f"PDF 抽出に失敗しました: {e}")

    categories = ensure_default_categories(db)

    txn_count = 0
    for et in result.transactions:
        txn = Transaction(
            account_id=account_id,
            date=et.date,
            amount=et.amount,
            description=et.description,
            raw_text=et.raw_text,
            confidence=et.confidence,
            source_import_id=record.id,
        )
        categorize_transaction(db, txn, categories)
        db.add(txn)
        txn_count += 1

    holding_count = 0
    for eh in result.holdings:
        db.add(
            Holding(
                account_id=account_id,
                ticker=eh.ticker,
                name=eh.name,
                quantity=eh.quantity,
                cost_basis=eh.cost_basis,
                market_value=eh.market_value,
                currency=eh.currency,
                as_of=eh.as_of or _fallback_as_of(result),
                source_import_id=record.id,
            )
        )
        holding_count += 1

    record.status = ImportStatus.completed
    record.transaction_count = txn_count
    record.holding_count = holding_count
    record.llm_cost_usd = result.cost_usd
    db.commit()
    db.refresh(record)
    return record


def _fallback_as_of(result: pdf_extractor.ExtractionResult):
    """holdings に as_of が無い場合、取引日の最大値か今日で代替。"""
    from datetime import date

    dates = [t.date for t in result.transactions]
    return max(dates) if dates else date.today()


@router.delete("/{import_id}", status_code=204)
def delete_import(import_id: int, db: Session = Depends(get_db)) -> None:
    """インポートを取り消す。紐づく取引・保有も削除する。"""
    record = db.get(PdfImport, import_id)
    if record is None:
        raise HTTPException(404, "インポートが見つかりません。")
    db.query(Transaction).filter(Transaction.source_import_id == import_id).delete()
    db.query(Holding).filter(Holding.source_import_id == import_id).delete()
    db.delete(record)
    db.commit()
