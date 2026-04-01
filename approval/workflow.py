"""
Approval workflow — state machine for recommendations.

States: pending → approved → applied
                → dismissed

Never writes to ~/.claude/ directly. Only prints copy-paste text.
"""
from data.db import get_recommendation, update_recommendation_status


def approve(rec_id: int) -> bool:
    """
    Print the proposal and mark as approved. Returns True if found.
    The user is expected to copy-paste and apply manually.
    """
    rec = get_recommendation(rec_id)
    if not rec:
        print(f"Recommendation #{rec_id} not found.")
        return False

    if rec["status"] not in ("pending",):
        print(f"Recommendation #{rec_id} is already '{rec['status']}'. Nothing to do.")
        return False

    print()
    print("─" * 60)
    print(f"Recommendation #{rec_id} — {rec['summary']}")
    print(f"Category:    {rec['category']}")
    print(f"Change type: {rec['change_type']}")
    if rec.get("target_file"):
        print(f"Target file: {rec['target_file']}")
    print()
    print("PROPOSED CHANGE:")
    print("─" * 60)
    print(rec["proposal_text"] or "(no proposal text)")
    print("─" * 60)
    print()
    print("Copy the text above and apply it manually. Claude Pulse never writes files automatically.")
    print()

    update_recommendation_status(rec_id, "approved")
    print(f"Recommendation #{rec_id} marked as APPROVED. Run again after applying to mark as applied.")
    print("  python manage.py applied", rec_id)
    print()
    return True


def dismiss(rec_id: int) -> bool:
    rec = get_recommendation(rec_id)
    if not rec:
        print(f"Recommendation #{rec_id} not found.")
        return False
    update_recommendation_status(rec_id, "dismissed")
    print(f"Recommendation #{rec_id} dismissed.")
    return True


def mark_applied(rec_id: int) -> bool:
    rec = get_recommendation(rec_id)
    if not rec:
        print(f"Recommendation #{rec_id} not found.")
        return False
    update_recommendation_status(rec_id, "applied")
    print(f"Recommendation #{rec_id} marked as APPLIED.")
    return True
