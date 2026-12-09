from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from .models import Booking, ReminderLog


def build_reminder_message(booking):
    local_date = timezone.localtime(booking.show.date).strftime('%d.%m.%Y %H:%M')
    subject = f'Przypomnienie o seansie: {booking.show.film.title}'
    body = (
        f'Cześć {booking.user.username},\n\n'
        f'przypominamy o nadchodzącym seansie, na który jesteś zapisany:\n'
        f'- Tytuł: {booking.show.film.title}\n'
        f'- Data i godzina: {local_date}\n'
        f'- Miejsce: {booking.show.place}\n\n'
        f'Jeśli zmienisz plany, możesz anulować zapis w zakładce Profil.\n'
        f'Pozdrawiamy,\nZespół Ocena filmów'
    )
    return subject, body


def send_reminder_for_booking(booking, force=False):
    if booking.reminder_sent is not None and not force:
        return 'already_sent'
    email = (booking.user.email or '').strip()
    if not email:
        return 'no_email'
    subject, body = build_reminder_message(booking)
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [email], fail_silently=False)
    booking.reminder_sent = timezone.now()
    booking.save(update_fields=['reminder_sent'])
    ReminderLog.objects.create(
        show=booking.show,
        user=booking.user,
        recipient_email=email,
        subject=subject,
        body=body,
    )
    return 'sent'


def send_upcoming_reminders(hours=None, shows=None, all_upcoming=False, force=False):
    now = timezone.now()
    bookings = Booking.objects.select_related('show', 'show__film', 'user').filter(show__date__gt=now)
    if shows is not None:
        bookings = bookings.filter(show__in=shows)
    elif not all_upcoming:
        window = settings.REMINDER_HOURS_BEFORE if hours is None else hours
        bookings = bookings.filter(show__date__lte=now + timedelta(hours=window))

    stats = {'sent': 0, 'skipped_no_email': 0, 'already_sent': 0}
    for booking in bookings.order_by('show__date', 'id'):
        result = send_reminder_for_booking(booking, force=force)
        if result == 'sent':
            stats['sent'] += 1
        elif result == 'no_email':
            stats['skipped_no_email'] += 1
        else:
            stats['already_sent'] += 1
    return stats
