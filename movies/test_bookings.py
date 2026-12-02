from datetime import timedelta
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Booking, Production, Show


class BookingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('anna')
        cls.other = User.objects.create_user('jan')
        cls.film = Production.objects.create(title='Film', description='Opis', kind='film', genre='Dramat', year=2026)
        cls.show = Show.objects.create(film=cls.film, date=timezone.now() + timedelta(days=1), place='Sala 1', seats=1)

    def setUp(self):
        self.join = reverse('join_show', args=[self.show.pk])
        self.leave = reverse('leave_show', args=[self.show.pk])
        self.detail = reverse('detail', args=[self.film.pk])
        self.client.force_login(self.user)

    def test_join_profile_and_cancel(self):
        self.assertContains(self.client.get(self.detail), 'Zapisz się na seans')
        response = self.client.post(self.join, {'user': self.other.pk}, follow=True)
        self.assertContains(response, 'Jesteś zapisany na ten seans')
        self.assertEqual(Booking.objects.get().user, self.user)
        response = self.client.get(reverse('profile'))
        self.assertContains(response, 'Sala 1')
        self.assertEqual(list(response.context['my_shows']), [self.show])
        self.client.post(self.leave)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(self.client.get(self.detail), 'Zapisz się na seans')

    def test_duplicate_and_full_show(self):
        self.client.post(self.join)
        self.client.post(self.join)
        self.assertEqual(Booking.objects.count(), 1)
        self.client.force_login(self.other)
        self.assertContains(self.client.post(self.join, follow=True), 'Brak wolnych miejsc')
        self.assertEqual(Booking.objects.count(), 1)
        self.assertEqual(len(self.client.get(reverse('profile')).context['my_shows']), 0)

    def test_cancel_only_own_booking_and_reuse_seat(self):
        self.client.post(self.join)
        self.client.force_login(self.other)
        self.client.post(self.leave, {'user': self.user.pk})
        self.assertTrue(Booking.objects.filter(user=self.user).exists())
        self.client.force_login(self.user)
        self.client.post(self.leave)
        self.client.force_login(self.other)
        self.client.post(self.join)
        self.assertEqual(Booking.objects.get().user, self.other)

    def test_closed_show(self):
        Booking.objects.create(show=self.show, user=self.user)
        self.show.date = timezone.now() - timedelta(minutes=1)
        self.show.save()
        self.client.post(self.leave)
        self.assertEqual(Booking.objects.count(), 1)
        self.client.force_login(self.other)
        self.assertContains(self.client.post(self.join, follow=True), 'Zapisy na ten seans są zamknięte')
        self.assertEqual(Booking.objects.count(), 1)

    def test_permissions_methods_and_csrf(self):
        for url in [self.join, self.leave]:
            self.assertEqual(self.client.get(url).status_code, 405)
            client = Client(enforce_csrf_checks=True)
            client.force_login(self.user)
            self.assertEqual(client.post(url).status_code, 403)
        self.client.logout()
        for url in [self.join, self.leave]:
            self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(Booking.objects.exists())

    def test_missing_show(self):
        for name in ['join_show', 'leave_show']:
            self.assertEqual(self.client.post(reverse(name, args=[999])).status_code, 404)

    def test_database_constraints_and_cascade(self):
        Booking.objects.create(show=self.show, user=self.user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Booking.objects.create(show=self.show, user=self.user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Show.objects.filter(pk=self.show.pk).update(seats=0)
        self.show.delete()
        self.assertFalse(Booking.objects.exists())

    def test_bad_review_keeps_show_list(self):
        response = self.client.post(reverse('add_review', args=[self.film.pk]), {'rating': 11})
        self.assertContains(response, 'Sala 1', status_code=400)

    def test_admin_can_create_show(self):
        self.user.is_staff = True
        self.user.is_superuser = True
        self.user.save()
        date = timezone.localtime(timezone.now() + timedelta(days=2))
        response = self.client.post(reverse('admin:movies_show_add'), {
            'film': self.film.pk, 'date_0': date.strftime('%Y-%m-%d'),
            'date_1': '18:00:00', 'place': 'Sala 2', 'seats': 20,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Show.objects.filter(place='Sala 2', seats=20).exists())
