from datetime import datetime
from types import SimpleNamespace
from django import forms
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import path
from django.utils import timezone
from .urls import urlpatterns as movie_urls


def stub(request, pk=None):
    return HttpResponse()


urlpatterns = list(movie_urls) + [
    path('film/<int:pk>/watchlist/', stub, name='toggle_watchlist'),
    path('profile/email/', stub, name='update_email'),
    path('show/<int:pk>/remind/', stub, name='send_my_reminder'),
]


class DummyEmailForm(forms.Form):
    email = forms.EmailField(label='Adres e-mail do przypomnień', required=False)


@override_settings(ROOT_URLCONF=__name__)
class ExtensionPageTests(SimpleTestCase):
    def setUp(self):
        self.user = User(username='danylo', email='danylo@example.com')
        self.film = SimpleNamespace(
            pk=1, title='Matrix', description='Cyberpunkowy klasyk',
            get_kind_display='Film', genre='Sci-Fi', year=1999,
            poster='', average_rating=9.0,
        )
        self.show = SimpleNamespace(
            pk=1, film=self.film,
            date=timezone.make_aware(datetime(2026, 12, 14, 19)),
            place='Sala 1', seats=10, total=1, free=9,
            joined=True, closed=False, reminder_sent=None,
        )

    def test_catalog_search_and_sort_controls(self):
        request = RequestFactory().get('/?q=Matrix&sort=rating')
        request.user = self.user
        html = render_to_string('movies/catalog.html', {
            'films': [self.film], 'genres': ['Sci-Fi'],
            'kind': '', 'genre': '', 'q': 'Matrix', 'sort': 'rating',
        }, request=request)
        self.assertIn('name="q"', html)
        self.assertIn('value="Matrix"', html)
        self.assertIn('name="sort"', html)
        self.assertIn('value="rating" selected', html)

    def test_detail_watchlist_and_reminder_controls(self):
        request = RequestFactory().get('/film/1/')
        request.user = self.user
        html = render_to_string('movies/detail.html', {
            'film': self.film, 'reviews': [], 'average': 9.0, 'form': DummyEmailForm(),
            'shows_ready': True, 'shows': [self.show],
            'in_watchlist': False, 'watchlist_count': 2,
        }, request=request)
        self.assertIn('Dodaj do „Do obejrzenia”', html)
        self.assertIn('action="/film/1/watchlist/"', html)
        self.assertIn('Wyślij przypomnienie', html)

    def test_profile_reminders_watchlist_and_error_pages(self):
        request = RequestFactory().get('/profile/')
        request.user = self.user
        log = SimpleNamespace(
            subject='Przypomnienie o seansie: Matrix',
            recipient_email='danylo@example.com',
            sent_at=timezone.make_aware(datetime(2026, 12, 13, 19)),
            body='Treść przypomnienia o seansie.',
        )
        item = SimpleNamespace(production=self.film)
        html = render_to_string('movies/profile.html', {
            'reviews': [], 'shows_ready': True, 'my_shows': [self.show],
            'watchlist': [item], 'email_form': DummyEmailForm(initial={'email': 'danylo@example.com'}),
            'my_reminders': [log],
        }, request=request)
        self.assertIn('Przypomnienia mailowe', html)
        self.assertIn('action="/profile/email/"', html)
        self.assertIn('Lista „Do obejrzenia”', html)
        self.assertIn('Przypomnienie o seansie: Matrix', html)
        self.assertIn('Nie znaleziono strony', render_to_string('404.html'))
        self.assertIn('Wystąpił błąd serwera', render_to_string('500.html'))
