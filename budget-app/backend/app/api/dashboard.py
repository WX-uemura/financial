"""ダッシュボード API。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import DashboardCashflow, DashboardNetWorth
from ..services import dashboard as dashboard_service

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/cashflow", response_model=DashboardCashflow)
def cashflow(
    months: int = Query(6, ge=1, le=36), db: Session = Depends(get_db)
) -> DashboardCashflow:
    return dashboard_service.cashflow(db, months=months)


@router.get("/net-worth", response_model=DashboardNetWorth)
def net_worth(
    months: int = Query(12, ge=1, le=60), db: Session = Depends(get_db)
) -> DashboardNetWorth:
    return dashboard_service.net_worth(db, months=months)
