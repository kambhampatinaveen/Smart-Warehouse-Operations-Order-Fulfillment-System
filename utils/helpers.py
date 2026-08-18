def status_class(status):
    return status.lower().replace(' ','-')

def log_activity(action, entity=None, entity_id=None, details=None, actor="System"):
    from models import get_db
    db = get_db()
    db.execute(
        "INSERT INTO activity_logs (action, entity, entity_id, details, actor) VALUES (?, ?, ?, ?, ?)",
        (action, entity, entity_id, details, actor)
    )
    db.commit()
    db.close()

def log_decision(decision_type, entity_type=None, entity_id=None, reason=None, recommendation=None, action_taken=None):
    from models import get_db
    db = get_db()
    db.execute(
        "INSERT INTO decision_logs (decision_type, entity_type, entity_id, reason, recommendation, action_taken) VALUES (?, ?, ?, ?, ?, ?)",
        (decision_type, entity_type, entity_id, reason, recommendation, action_taken)
    )
    db.commit()
    db.close()

def create_notification(message, severity="Info"):
    from models import get_db
    db = get_db()
    db.execute(
        "INSERT INTO notifications (message, severity) VALUES (?, ?)",
        (message, severity)
    )
    db.commit()
    db.close()
