"""Performance review, goals, ratings, feedback, and acknowledgement tests."""

from httpx import AsyncClient


async def test_performance_review_lifecycle(client: AsyncClient, actors: dict):
    emp_id = str(actors["employee"]["employee_id"])

    # Employee cannot create a performance review
    forb = await client.post(
        "/api/v1/performance/reviews",
        headers=actors["employee"]["headers"],
        json={
            "employee_id": emp_id,
            "review_period": "2026-Q4",
            "review_date": "2026-11-26",
            "rating": 5,
        },
    )
    assert forb.status_code == 403

    # Manager creates a submitted review with goals and feedback
    create_resp = await client.post(
        "/api/v1/performance/reviews",
        headers=actors["manager"]["headers"],
        json={
            "employee_id": emp_id,
            "review_period": "2026-Q4",
            "review_date": "2026-11-26",
            "rating": 5,
            "goals": [
                {
                    "title": "Deliver EEMS Payroll Service",
                    "status": "exceeded",
                    "target_date": "2026-11-15",
                    "score": 5,
                }
            ],
            "strengths": "Strong architecture and ownership",
            "areas_for_improvement": "Share more design docs early",
            "manager_feedback": "Outstanding quarter.",
            "status": "submitted",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    review_id = create_resp.json()["id"]

    # Employee reads own review and acknowledges it
    get_own = await client.get(
        f"/api/v1/performance/reviews/{review_id}",
        headers=actors["employee"]["headers"],
    )
    assert get_own.status_code == 200

    ack_resp = await client.post(
        f"/api/v1/performance/reviews/{review_id}/acknowledge",
        headers=actors["employee"]["headers"],
        json={"employee_comments": "Thank you for the constructive feedback!"},
    )
    assert ack_resp.status_code == 200
    assert ack_resp.json()["status"] == "acknowledged"
    assert ack_resp.json()["employee_comments"] == "Thank you for the constructive feedback!"

    # Acknowledged review cannot be edited afterwards
    edit_after = await client.patch(
        f"/api/v1/performance/reviews/{review_id}",
        headers=actors["manager"]["headers"],
        json={"rating": 3},
    )
    assert edit_after.status_code == 422
