from datetime import timedelta
from io import StringIO
from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Booking, Production, ReminderLog, Review, Show, WatchlistItem
from .reminders import send_upcoming_reminders


class ReminderAndExtensionBackendTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('anna', email='anna@example.com', password='Test-password-582!')
        cls.no_email = User.objects.create_user('marek', email='', password='Test-password-582!')
        cls.film_a = Production.objects.create(
            title='Incepcja', description='Sen we śnie', kind='film', genre='Sci-Fi', year=2010,
        )
        cls.film_b = Production.objects.create(
            title='Chernobyl', description='Miniserial historyczny', kind='serial', genre='Dramat', year=2019,
        )
        cls.upcoming = Show.objects.create(
            film=cls.film_a, date=timezone.now() + timedelta(hours=6), place='Sala 1', seats=10,
        )
        cls.later = Show.objects.create(
            film=cls.film_b, date=timezone.now() + timedelta(days=5), place='Sala 2', seats=10,
        )
        cls.past = Show.objects.create(
            film=cls.film_a, date=timezone.now() - timedelta(hours=2), place='Sala 3', seats=10,
        )

    def test_send_upcoming_reminders_and_no_duplicates(self):
        b_ok = Booking.objects.create(show=self.upcoming, user=self.user)
        Booking.objects.create(show=self.upcoming, user=self.no_email)
        Booking.objects.create(show=self.later, user=self.user)
        Booking.objects.create(show=self.past, user=self.user)

        stats = send_upcoming_reminders(hours=24)
        self.assertEqual(stats, {'sent': 1, 'skipped_no_email': 1, 'already_sent': 0})
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['anna@example.com'])
        self.assertIn('Incepcja', mail.outbox[0].subject)
        self.assertIn('Sala 1', mail.outbox[0].body)
        self.assertIn('anna', mail.outbox[0].body)

        b_ok.refresh_from_db()
        self.assertIsNotNone(b_ok.reminder_sent)
        log = ReminderLog.objects.get()
        self.assertEqual(log.recipient_email, 'anna@example.com')
        self.assertEqual(log.show, self.upcoming)

        # Second call does not resend already sent reminder
        stats_again = send_upcoming_reminders(hours=24)
        self.assertEqual(stats_again, {'sent': 0, 'skipped_no_email': 1, 'already_sent': 1})
        self.assertEqual(len(mail.outbox), 1)

    def test_management_command_send_reminders(self):
        Booking.objects.create(show=self.upcoming, user=self.user)
        Booking.objects.create(show=self.later, user=self.user)
        out = StringIO()
        call_command('send_reminders', '--all-upcoming', stdout=out)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn('Wysłano przypomnień: 2', out.getvalue())

    def test_send_my_reminder_endpoint(self):
        Booking.objects.create(show=self.upcoming, user=self.user)
        Booking.objects.create(show=self.upcoming, user=self.no_email)
        url = reverse('send_my_reminder', args=[self.upcoming.pk])

        # Guest redirected
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(len(mail.outbox), 0)

        # User without email gets error message
        self.client.force_login(self.no_email)
        response = self.client.post(url, follow=True)
        self.assertContains(response, 'Uzupełnij najpierw adres e-mail')
        self.assertEqual(len(mail.outbox), 0)

        # User with email receives reminder once
        self.client.force_login(self.user)
        response = self.client.post(url, follow=True)
        self.assertContains(response, 'Wysłano przypomnienie e-mail')
        self.assertEqual(len(mail.outbox), 1)

        # Second click does not duplicate email
        response = self.client.post(url, follow=True)
        self.assertContains(response, 'zostało już wcześniej wysłane')
        self.assertEqual(len(mail.outbox), 1)

        # Past show rejected
        Booking.objects.create(show=self.past, user=self.user)
        response = self.client.post(reverse('send_my_reminder', args=[self.past.pk]), follow=True)
        self.assertContains(response, 'zakończonego seansu')

    def test_admin_send_reminders_action(self):
        Booking.objects.create(show=self.upcoming, user=self.user)
        admin = User.objects.create_superuser('super', email='admin@example.com', password='Admin-password-792!')
        self.client.force_login(admin)
        response = self.client.post(reverse('admin:movies_show_changelist'), {
            'action': 'send_reminders_action',
            '_selected_action': [self.upcoming.pk],
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(ReminderLog.objects.count(), 1)

    def test_register_with_email_and_profile_email_update(self):
        response = self.client.post(reverse('register'), {
            'username': 'kasia',
            'email': 'kasia@example.com',
            'password1': 'Silne-haslo-941!',
            'password2': 'Silne-haslo-941!',
        })
        self.assertRedirects(response, reverse('profile'))
        kasia = User.objects.get(username='kasia')
        self.assertEqual(kasia.email, 'kasia@example.com')

        # Invalid email returns 400 and does not overwrite
        response = self.client.post(reverse('update_email'), {'email': 'niepoprawny-email'})
        self.assertEqual(response.status_code, 400)
        kasia.refresh_from_db()
        self.assertEqual(kasia.email, 'kasia@example.com')

        # Valid update saves email
        response = self.client.post(reverse('update_email'), {'email': 'nowy@example.com'}, follow=True)
        self.assertEqual(response.status_code, 200)
        kasia.refresh_from_db()
        self.assertEqual(kasia.email, 'nowy@example.com')

    def test_catalog_search_and_sort(self):
        Review.objects.create(production=self.film_a, user=self.user, rating=7)
        Review.objects.create(production=self.film_b, user=self.user, rating=10)

        # Search by title / description
        res = self.client.get(reverse('catalog'), {'q': 'sen'})
        self.assertEqual(list(res.context['films']), [self.film_a])

        # Sort by rating desc
        res = self.client.get(reverse('catalog'), {'sort': 'rating'})
        self.assertEqual(list(res.context['films']), [self.film_b, self.film_a])

        # Sort by year desc and asc
        res = self.client.get(reverse('catalog'), {'sort': 'year_desc'})
        self.assertEqual(list(res.context['films']), [self.film_b, self.film_a])
        res = self.client.get(reverse('catalog'), {'sort': 'year_asc'})
        self.assertEqual(list(res.context['films']), [self.film_a, self.film_b])

    def test_watchlist_toggle_permissions_and_constraints(self):
        url = reverse('toggle_watchlist', args=[self.film_a.pk])
        # Guest redirected
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(WatchlistItem.objects.count(), 0)

        # GET rejected and CSRF enforced
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        self.assertEqual(csrf_client.post(url).status_code, 403)

        # Toggle add then remove
        self.assertRedirects(self.client.post(url), reverse('detail', args=[self.film_a.pk]))
        self.assertTrue(WatchlistItem.objects.filter(user=self.user, production=self.film_a).exists())
        profile_res = self.client.get(reverse('profile'))
        self.assertEqual(len(profile_res.context['watchlist']), 1)

        # DB unique constraint
        with self.assertRaises(IntegrityError), transaction.atomic():
            WatchlistItem.objects.create(user=self.user, production=self.film_a)

        # Toggle remove
        self.client.post(url)
        self.assertFalse(WatchlistItem.objects.filter(user=self.user, production=self.film_a).exists())
