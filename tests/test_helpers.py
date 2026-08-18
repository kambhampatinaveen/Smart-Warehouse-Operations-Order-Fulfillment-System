from utils.helpers import status_class, log_activity, log_decision, create_notification

def test_status_class():
    assert status_class("Quality Passed") == "quality-passed"
    assert status_class("Pending") == "pending"
    assert status_class("Partially Allocated") == "partially-allocated"

def test_log_activity(db_conn):
    log_activity(action="Test Action", entity="Test Entity", entity_id=999, details="Test details", actor="Test Actor")
    row = db_conn.execute("SELECT * FROM activity_logs WHERE entity_id=999").fetchone()
    assert row is not None
    assert row['action'] == "Test Action"
    assert row['entity'] == "Test Entity"
    assert row['details'] == "Test details"
    assert row['actor'] == "Test Actor"

def test_log_decision(db_conn):
    log_decision(
        decision_type="Test Decision",
        entity_type="Order",
        entity_id=888,
        reason="Test reason",
        recommendation="Test recommendation",
        action_taken="Test action taken"
    )
    row = db_conn.execute("SELECT * FROM decision_logs WHERE entity_id=888").fetchone()
    assert row is not None
    assert row['decision_type'] == "Test Decision"
    assert row['entity_type'] == "Order"
    assert row['reason'] == "Test reason"
    assert row['recommendation'] == "Test recommendation"
    assert row['action_taken'] == "Test action taken"

def test_create_notification(db_conn):
    create_notification(message="Test Notification Message", severity="Critical")
    row = db_conn.execute("SELECT * FROM notifications WHERE message='Test Notification Message'").fetchone()
    assert row is not None
    assert row['severity'] == "Critical"
    assert row['read_status'] == 0
