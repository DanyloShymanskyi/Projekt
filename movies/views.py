from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .forms import ProfileEmailForm, RegisterForm, ReviewForm
from .models import Booking, Production, ReminderLog, Review, Show, WatchlistItem
from .reminders import send_reminder_for_booking


@require_GET
def catalog(request):
    films = Production.objects.annotate(average_rating=Avg('reviews__rating'))
    kind = request.GET.get('kind', '')
    genre = request.GET.get('genre', '')
    q = request.GET.get('q', '').strip()
    sort = request.GET.get('sort', '')
    if kind:
        films = films.filter(kind=kind)
    if genre:
        films = films.filter(genre=genre)
    if q:
        films = films.filter(Q(title__icontains=q) | Q(description__icontains=q))
    if sort == 'rating':
        films = films.order_by(F('average_rating').desc(nulls_last=True), 'title', 'id')
    elif sort == 'year_desc':
        films = films.order_by('-year', 'title', 'id')
    elif sort == 'year_asc':
        films = films.order_by('year', 'title', 'id')
    else:
        films = films.order_by('title', 'id')
    genres = Production.objects.values_list('genre', flat=True).distinct().order_by('genre')
    data = {'films': films, 'genres': genres, 'kind': kind, 'genre': genre, 'q': q, 'sort': sort}
    return render(request, 'movies/catalog.html', data)


def _detail_context(request, film, form):
    reviews = film.reviews.select_related('user')
    in_watchlist = False
    if request.user.is_authenticated:
        in_watchlist = WatchlistItem.objects.filter(user=request.user, production=film).exists()
    return {
        'film': film,
        'reviews': reviews,
        'average': film.average(),
        'form': form,
        'shows_ready': True,
        'shows': show_list(request.user, film.shows.all()),
        'in_watchlist': in_watchlist,
        'watchlist_count': film.watchlisted_by.count(),
    }


@require_GET
def detail(request, pk):
    film = get_object_or_404(Production, pk=pk)
    review = None
    if request.user.is_authenticated:
        review = film.reviews.filter(user=request.user).first()
    form = ReviewForm(instance=review)
    return render(request, 'movies/detail.html', _detail_context(request, film, form))


@login_required
@require_POST
def add_review(request, pk):
    film = get_object_or_404(Production, pk=pk)
    form = ReviewForm(request.POST)
    if form.is_valid():
        Review.objects.update_or_create(
            production=film, user=request.user,
            defaults={'rating': form.cleaned_data['rating'], 'text': form.cleaned_data['text']},
        )
        messages.success(request, 'Zapisano Twoją ocenę i opinię.')
        return redirect('detail', pk=film.pk)
    messages.error(request, 'Nie udało się zapisać oceny. Popraw błędy w formularzu.')
    return render(request, 'movies/detail.html', _detail_context(request, film, form), status=400)


@require_GET
def ranking(request):
    films = Production.objects.annotate(
        average_rating=Avg('reviews__rating'), review_count=Count('reviews'),
    )
    films = films.filter(review_count__gt=0)
    films = films.order_by('-average_rating', '-review_count', 'title', 'id')[:10]
    return render(request, 'movies/ranking.html', {'films': films})


@require_http_methods(['GET', 'POST'])
def register(request):
    form = RegisterForm()
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Konto zostało utworzone.')
            return redirect('profile')
    return render(request, 'registration/register.html', {'form': form})


def _profile_context(request, email_form=None):
    reviews = request.user.reviews.select_related('production')
    watchlist = request.user.watchlist.select_related('production')
    my_reminders = ReminderLog.objects.filter(user=request.user).select_related('show__film')[:10]
    return {
        'reviews': reviews,
        'shows_ready': True,
        'my_shows': show_list(request.user, Show.objects.filter(bookings__user=request.user)),
        'watchlist': watchlist,
        'email_form': email_form or ProfileEmailForm(instance=request.user),
        'my_reminders': my_reminders,
    }


@login_required
@require_GET
def profile(request):
    return render(request, 'movies/profile.html', _profile_context(request))


@login_required
@require_POST
def update_email(request):
    form = ProfileEmailForm(request.POST, instance=request.user)
    if form.is_valid():
        form.save()
        if request.user.email:
            messages.success(request, 'Zapisano adres e-mail do przypomnień.')
        else:
            messages.info(request, 'Usunięto adres e-mail – przypomnienia nie będą wysyłane.')
        return redirect('profile')
    messages.error(request, 'Podaj poprawny adres e-mail.')
    return render(request, 'movies/profile.html', _profile_context(request, email_form=form), status=400)


@login_required
@require_POST
def toggle_watchlist(request, pk):
    film = get_object_or_404(Production, pk=pk)
    item, created = WatchlistItem.objects.get_or_create(user=request.user, production=film)
    if created:
        messages.success(request, f'Dodano „{film.title}” do listy „Do obejrzenia”.')
    else:
        item.delete()
        messages.info(request, f'Usunięto „{film.title}” z listy „Do obejrzenia”.')
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('detail', pk=film.pk)


def show_list(user, shows):
    joined_map = {}
    if user.is_authenticated:
        joined_map = dict(user.bookings.values_list('show_id', 'reminder_sent'))
    shows = shows.select_related('film').annotate(total=Count('bookings'))
    now = timezone.now()
    for show in shows:
        show.free = max(0, show.seats - show.total)
        show.joined = show.pk in joined_map
        show.reminder_sent = joined_map.get(show.pk)
        show.closed = show.date <= now
    return shows


@login_required
@require_POST
def join_show(request, pk):
    with transaction.atomic():
        Show.objects.filter(pk=pk).update(seats=F('seats'))
        show = get_object_or_404(Show, pk=pk)
        if show.date <= timezone.now():
            messages.error(request, 'Zapisy na ten seans są zamknięte.')
        elif show.bookings.filter(user=request.user).exists():
            messages.info(request, 'Jesteś już zapisany na ten seans.')
        elif show.bookings.count() >= show.seats:
            messages.error(request, 'Brak wolnych miejsc.')
        else:
            Booking.objects.create(show=show, user=request.user)
            if request.user.email:
                messages.success(request, 'Zapisano na seans. Przypomnienie wyślemy na Twój adres e-mail.')
            else:
                messages.success(request, 'Zapisano na seans. Uzupełnij adres e-mail w profilu, aby otrzymywać przypomnienia.')
    return redirect('detail', pk=show.film_id)


@login_required
@require_POST
def leave_show(request, pk):
    with transaction.atomic():
        Show.objects.filter(pk=pk).update(seats=F('seats'))
        show = get_object_or_404(Show, pk=pk)
        if show.date <= timezone.now():
            messages.error(request, 'Zapisy na ten seans są zamknięte.')
        else:
            show.bookings.filter(user=request.user).delete()
            messages.success(request, 'Anulowano zapis.')
    return redirect('detail', pk=show.film_id)


@login_required
@require_POST
def send_my_reminder(request, pk):
    show = get_object_or_404(Show, pk=pk)
    if show.date <= timezone.now():
        messages.error(request, 'Nie można wysłać przypomnienia dla zakończonego seansu.')
    else:
        booking = show.bookings.select_related('show', 'show__film', 'user').filter(user=request.user).first()
        if not booking:
            messages.error(request, 'Nie jesteś zapisany na ten seans.')
        else:
            result = send_reminder_for_booking(booking, force=False)
            if result == 'sent':
                messages.success(request, f'Wysłano przypomnienie e-mail na adres {request.user.email}.')
            elif result == 'no_email':
                messages.error(request, 'Uzupełnij najpierw adres e-mail w profilu, aby otrzymać przypomnienie.')
            else:
                messages.info(request, 'Przypomnienie dla tego seansu zostało już wcześniej wysłane.')
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('profile')
