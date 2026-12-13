from enum import StrEnum


class RoleName(StrEnum):
    STUDENT = "student"
    MENTOR = "mentor"
    COUNSELLOR = "counsellor"
    FINANCIAL_AID = "financial_aid"
    HOSTEL_WARDEN = "hostel_warden"
    ADMIN = "admin"


class Tier(StrEnum):
    GREEN = "green"
    WATCH = "watch"
    PRIORITY = "priority"
    URGENT = "urgent"


TIER_DISPLAY = {
    Tier.GREEN: "No current flag",
    Tier.WATCH: "Monitoring suggested",
    Tier.PRIORITY: "Review recommended",
    Tier.URGENT: "Prompt review recommended",
}


class AlertStatus(StrEnum):
    NEW = "NEW"
    UNDER_REVIEW = "UNDER_REVIEW"
    INTERVENTION_CREATED = "INTERVENTION_CREATED"
    FOLLOW_UP = "FOLLOW_UP"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class InterventionCategory(StrEnum):
    ACADEMIC_SUPPORT = "Academic support"
    FINANCIAL_ASSISTANCE = "Financial assistance"
    COUNSELLING_REFERRAL = "Counselling referral"
    ATTENDANCE_SUPPORT = "Attendance support"
    ACCOMMODATION_SUPPORT = "Accommodation support"
    GENERAL_SUPPORT = "General student support"


class InterventionStatus(StrEnum):
    PLANNED = "PLANNED"
    IN_PROGRESS = "IN_PROGRESS"
    FOLLOW_UP_REQUIRED = "FOLLOW_UP_REQUIRED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class FollowupOutcome(StrEnum):
    CONTACT_ATTEMPTED = "contact_attempted"
    STUDENT_CONTACTED = "student_contacted"
    SUPPORT_ACCEPTED = "support_accepted"
    SUPPORT_DECLINED = "support_declined"
    FOLLOWUP_REQUIRED = "follow_up_required"
    UNABLE_TO_CONTACT = "unable_to_contact"
