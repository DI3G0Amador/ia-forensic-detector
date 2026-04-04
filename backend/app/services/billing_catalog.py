"""Catalogo central de planos e produtos avulsos de pagamento."""

from __future__ import annotations

from copy import deepcopy


PLANS = {
    "free": {
        "id": "free",
        "name": "Free",
        "price_monthly": 0.0,
        "credits_per_month": 5,
        "reports_per_month": 0,
        "instagram_per_month": 0,
        "videos_per_month": 0,
        "history_window": "7 dias",
        "priority_support": False,
        "notes": "Teste / Curiosos",
    },
    "basic": {
        "id": "basic",
        "name": "Basic",
        "price_monthly": 19.90,
        "credits_per_month": 30,
        "reports_per_month": 10,
        "instagram_per_month": 10,
        "videos_per_month": 0,
        "history_window": "60 dias",
        "priority_support": False,
        "notes": "Influencers pequenos",
    },
    "advanced": {
        "id": "advanced",
        "name": "Advanced",
        "price_monthly": 39.90,
        "credits_per_month": 80,
        "reports_per_month": -1,
        "instagram_per_month": 30,
        "videos_per_month": 10,
        "history_window": "180 dias",
        "priority_support": True,
        "notes": "Agencias medias",
    },
    "pro": {
        "id": "pro",
        "name": "Pro",
        "price_monthly": 79.90,
        "credits_per_month": 250,
        "reports_per_month": -1,
        "instagram_per_month": -1,
        "videos_per_month": -1,
        "history_window": "1 ano",
        "priority_support": True,
        "notes": "Agencias grandes / Profissionais",
    },
}


PACKS = {
    "credits_10": {
        "id": "credits_10",
        "name": "10 Creditos",
        "price": 12.90,
        "type": "credit_pack",
        "credits": 10,
    },
    "credits_50": {
        "id": "credits_50",
        "name": "50 Creditos",
        "price": 49.90,
        "type": "credit_pack",
        "credits": 50,
    },
    "premium_report": {
        "id": "premium_report",
        "name": "1 Relatorio Premium (PDF)",
        "price": 49.90,
        "type": "premium_report",
        "credits": 0,
    },
}


def get_catalog() -> dict:
    return {
        "plans": deepcopy(list(PLANS.values())),
        "packs": deepcopy(list(PACKS.values())),
    }


def get_plan(plan_id: str) -> dict | None:
    plan = PLANS.get(plan_id)
    return deepcopy(plan) if plan else None


def get_pack(pack_id: str) -> dict | None:
    pack = PACKS.get(pack_id)
    return deepcopy(pack) if pack else None
