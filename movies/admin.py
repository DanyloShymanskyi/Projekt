from django.contrib import admin, messages
from .models import Production, Review, Show, Booking, ReminderLog, WatchlistItem
from .reminders import send_upcoming_reminders


@admin.register(Production)
class ProductionAdmin(admin.ModelAdmin):
    list_display = ['title', 'kind', 'genre', 'year']
    list_filter = ['kind', 'genre']
    search_fields = ['title']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['production', 'user', 'rating', 'created']
    list_filter = ['rating']
    search_fields = ['production__title', 'user__username', 'text']


@admin.register(Show)
class ShowAdmin(admin.ModelAdmin):
    list_display = ['film', 'date', 'place', 'seats', 'booking_count']
    list_filter = ['date']
    search_fields = ['film__title', 'place']
    readonly_fields = ['seats']
    actions = ['send_reminders_action']

    def get_readonly_fields(self, request, obj=None):
        return ['seats'] if obj else []

    @admin.display(description='Zapisanych')
    def booking_count(self, obj):
        return obj.bookings.count()

    @admin.action(description='Wyślij przypomnienia e-mail dla wybranych seansów')
    def send_reminders_action(self, request, queryset):
        stats = send_upcoming_reminders(shows=queryset, force=False)
        self.message_user(
            request,
            f"Wysłano przypomnień: {stats['sent']} "
            f"(pominięto bez e-maila: {stats['skipped_no_email']}, "
            f"już wysłane: {stats['already_sent']}).",
            level=messages.SUCCESS if stats['sent'] else messages.INFO,
        )


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ['show', 'user', 'created', 'reminder_sent']
    search_fields = ['show__film__title', 'user__username']
    readonly_fields = ['show', 'user', 'created', 'reminder_sent']

    def has_add_permission(self, request):
        return False


@admin.register(ReminderLog)
class ReminderLogAdmin(admin.ModelAdmin):
    list_display = ['show', 'user', 'recipient_email', 'subject', 'sent_at']
    list_filter = ['sent_at']
    search_fields = ['show__film__title', 'user__username', 'recipient_email', 'subject']
    readonly_fields = ['show', 'user', 'recipient_email', 'subject', 'body', 'sent_at']

    def has_add_permission(self, request):
        return False


@admin.register(WatchlistItem)
class WatchlistItemAdmin(admin.ModelAdmin):
    list_display = ['user', 'production', 'created']
    search_fields = ['user__username', 'production__title']
