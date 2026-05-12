from antt_monitor.services.antt_service import ANTTService
from antt_monitor.services.email_service import EmailService
from antt_monitor.services.monitor_service import MonitorService
from antt_monitor.services.pdf_service import PDFService
from antt_monitor.services.state_service import StateService
from antt_monitor.settings.config import load_config
from antt_monitor.settings.logging_config import configure_logging


def main() -> int:
    configure_logging()
    config = load_config()

    monitor_service = MonitorService(
        config=config,
        antt_service=ANTTService(config.antt),
        state_service=StateService(config.state_file, config.max_seen_keys),
        pdf_service=PDFService(
            output_dir=config.output_dir,
            font_regular=config.font_regular,
            font_bold=config.font_bold,
            keep_sent_pdfs=config.keep_sent_pdfs,
            log_item_details=config.log_item_details,
        ),
        email_service=EmailService(config.smtp),
    )
    return monitor_service.run()
