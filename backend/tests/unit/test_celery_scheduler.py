import logging
from unittest.mock import patch
from app.workers.celery_app import celery_app
from app.workers.tasks import monitor_all_regions_task


def test_celery_tasks_registered_and_15m_task_runs(caplog):
    # Verify include=["app.workers.tasks"] registered all scheduled tasks
    assert "app.workers.tasks" in celery_app.conf.include
    assert "disastermind.monitor_all_regions" in celery_app.tasks
    assert "disastermind.ingest_active_incidents" in celery_app.tasks
    assert "disastermind.orchestrate_incident" in celery_app.tasks
    assert "disastermind.optimize_incident" in celery_app.tasks

    # Verify 15-min beat schedule
    sched = celery_app.conf.beat_schedule["monitor-regions-every-15m"]
    assert sched["task"] == "disastermind.monitor_all_regions"
    assert sched["schedule"] == 900.0

    # Execute the 15-min task eagerly with an empty/mocked DB session and verify execution log
    with caplog.at_level(logging.INFO):
        with patch("app.workers.tasks.SessionLocal") as mock_session_cls:
            mock_db = mock_session_cls.return_value.__enter__.return_value
            mock_db.scalars.return_value.all.return_value = []
            res = monitor_all_regions_task.apply().get()

    assert res == {"regions_monitored": 0, "escalated_incidents": 0}
