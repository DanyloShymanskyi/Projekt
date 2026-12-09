from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Avg, Q


class Production(models.Model):
    title = models.CharField('tytuł', max_length=200)
    description = models.TextField('opis')
    kind = models.CharField('typ', max_length=10, choices=[('film', 'Film'), ('serial', 'Serial')])
    genre = models.CharField('gatunek', max_length=100)
    year = models.PositiveIntegerField('rok', validators=[MinValueValidator(1888)])
    poster = models.URLField('link do plakatu', blank=True)

    def __str__(self):
        return self.title

    def average(self):
        return self.reviews.aggregate(result=Avg('rating'))['result']


class Review(models.Model):
    production = models.ForeignKey(Production, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField('ocena', validators=[MinValueValidator(1), MaxValueValidator(10)])
    text = models.TextField('opinia', blank=True, max_length=5000)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created', '-id']
        constraints = [
            models.UniqueConstraint(fields=['production', 'user'], name='one_review_per_user'),
            models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=10), name='rating_from_1_to_10'),
        ]

    def __str__(self):
        return f'{self.user} - {self.production}: {self.rating}'


class Show(models.Model):
    film = models.ForeignKey(Production, on_delete=models.CASCADE, related_name='shows')
    date = models.DateTimeField('data')
    place = models.CharField('miejsce', max_length=200)
    seats = models.PositiveIntegerField('liczba miejsc', validators=[MinValueValidator(1)])

    class Meta:
        ordering = ['date', 'id']
        constraints = [models.CheckConstraint(condition=Q(seats__gte=1), name='show_has_seats')]

    def __str__(self):
        return f'{self.film} - {self.place}'


class Booking(models.Model):
    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name='bookings')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='bookings')
    created = models.DateTimeField(auto_now_add=True)
    reminder_sent = models.DateTimeField('wysłano przypomnienie', null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['show', 'user'], name='one_booking_per_user')]

    def __str__(self):
        return f'{self.user} - {self.show}'


class ReminderLog(models.Model):
    show = models.ForeignKey(Show, on_delete=models.CASCADE, related_name='reminder_logs', verbose_name='seans')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reminder_logs', verbose_name='użytkownik')
    recipient_email = models.EmailField('adresat')
    subject = models.CharField('temat', max_length=200)
    body = models.TextField('treść')
    sent_at = models.DateTimeField('data wysłania', auto_now_add=True)

    class Meta:
        ordering = ['-sent_at', '-id']

    def __str__(self):
        return f'{self.recipient_email} - {self.show}'


class WatchlistItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='watchlist', verbose_name='użytkownik')
    production = models.ForeignKey(Production, on_delete=models.CASCADE, related_name='watchlisted_by', verbose_name='produkcja')
    created = models.DateTimeField('dodano', auto_now_add=True)

    class Meta:
        ordering = ['-created', '-id']
        constraints = [models.UniqueConstraint(fields=['user', 'production'], name='one_watchlist_per_user')]

    def __str__(self):
        return f'{self.user} - {self.production}'
