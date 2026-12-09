from django.conf import settings
from django.core.management.base import BaseCommand
from movies.reminders import send_upcoming_reminders


class Command(BaseCommand):
    help = 'Wysyła przypomnienia e-mail do użytkowników zapisanych na nadchodzące seanse.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--hours',
            type=int,
            default=settings.REMINDER_HOURS_BEFORE,
            help='Okno czasowe w godzinach przed seansem (domyślnie REMINDER_HOURS_BEFORE).',
        )
        parser.add_argument(
            '--all-upcoming',
            action='store_true',
            help='Wyślij przypomnienia dla wszystkich nadchodzących seansów (niezależnie od okna godzin).',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Wyślij ponownie nawet jeśli przypomnienie zostało już wcześniej wysłane.',
        )

    def handle(self, *args, **options):
        stats = send_upcoming_reminders(
            hours=options['hours'],
            all_upcoming=options['all_upcoming'],
            force=options['force'],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Wysłano przypomnień: {stats['sent']} | "
                f"Pominięto (brak e-maila): {stats['skipped_no_email']} | "
                f"Już wysłane wcześniej: {stats['already_sent']}"
            )
        )
