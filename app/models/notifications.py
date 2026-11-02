from datetime import datetime, timezone

from app.extensions import db


class NotificationPreference(db.Model):
    __tablename__ = "notification_preferences"

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    enabled = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )
    lead_minutes = db.Column(
        db.Integer,
        nullable=False,
        default=15,
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        db.CheckConstraint(
            "lead_minutes IN (5, 10, 15, 30)",
            name="ck_notification_preference_lead_minutes",
        ),
    )


class PushSubscription(db.Model):
    __tablename__ = "push_subscriptions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    endpoint = db.Column(
        db.Text,
        nullable=False,
    )
    endpoint_hash = db.Column(
        db.String(64),
        nullable=False,
        unique=True,
    )
    p256dh = db.Column(
        db.String(128),
        nullable=False,
    )
    auth = db.Column(
        db.String(64),
        nullable=False,
    )
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class ReminderDelivery(db.Model):
    __tablename__ = "reminder_deliveries"

    id = db.Column(db.Integer, primary_key=True)
    push_subscription_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "push_subscriptions.id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    class_event_id = db.Column(
        db.Integer,
        db.ForeignKey("class_events.id", ondelete="CASCADE"),
        nullable=False,
    )
    class_date = db.Column(
        db.Date,
        nullable=False,
    )
    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending",
    )
    attempts = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )
    last_attempt_at = db.Column(
        db.DateTime,
        nullable=True,
    )
    next_attempt_at = db.Column(
        db.DateTime,
        nullable=True,
    )
    delivered_at = db.Column(
        db.DateTime,
        nullable=True,
    )

    __table_args__ = (
        db.UniqueConstraint(
            "push_subscription_id",
            "class_event_id",
            "class_date",
            name="uq_reminder_delivery_subscription_event_date",
        ),
        db.Index(
            "idx_reminder_delivery_retry",
            "status",
            "next_attempt_at",
        ),
    )
