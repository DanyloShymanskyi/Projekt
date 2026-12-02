from django.contrib import admin
from .models import Production, Review, Show, Booking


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
    list_display = ['film', 'date', 'place', 'seats']
    list_filter = ['date']
    search_fields = ['film__title', 'place']
    readonly_fields = ['seats']

    def get_readonly_fields(self, request, obj=None):
        return ['seats'] if obj else []


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ['show', 'user', 'created']
    search_fields = ['show__film__title', 'user__username']
    readonly_fields = ['show', 'user', 'created']

    def has_add_permission(self, request):
        return False
