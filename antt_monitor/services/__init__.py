__all__ = ["ANTTService", "EmailService", "MonitorService", "PDFService", "StateService"]


def __getattr__(name: str):
    if name == "ANTTService":
        from antt_monitor.services.antt_service import ANTTService

        return ANTTService
    if name == "EmailService":
        from antt_monitor.services.email_service import EmailService

        return EmailService
    if name == "MonitorService":
        from antt_monitor.services.monitor_service import MonitorService

        return MonitorService
    if name == "PDFService":
        from antt_monitor.services.pdf_service import PDFService

        return PDFService
    if name == "StateService":
        from antt_monitor.services.state_service import StateService

        return StateService
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
