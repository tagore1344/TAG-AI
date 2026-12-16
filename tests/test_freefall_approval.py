"""Tests for task-bound, single-use desktop approval grants."""
from __future__ import annotations

from core.tools.freefall_approval import ApprovalGrant


def test_approval_grant_is_bound_to_exact_task_and_single_use():
    grant = ApprovalGrant("click Save")
    assert grant.consume("click Save") is True
    assert grant.consume("click Save") is False


def test_approval_grant_does_not_authorize_a_different_task():
    grant = ApprovalGrant("click Save")
    assert grant.consume("click Delete") is False
    assert grant.consume("click Save") is True


def test_approval_grant_expires(monkeypatch):
    grant = ApprovalGrant("click Save")
    monkeypatch.setattr(
        "core.tools.freefall_approval.time.monotonic",
        lambda: grant._expires_at + 1.0,
    )
    assert grant.consume("click Save") is False


def test_approval_grant_rejects_empty_task():
    try:
        ApprovalGrant(" ")
    except ValueError as exc:
        assert "empty task" in str(exc)
    else:
        raise AssertionError("An approval grant must not be issued for an empty task.")
