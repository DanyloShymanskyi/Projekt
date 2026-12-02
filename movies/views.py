from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Avg, Count, F
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from .forms import ReviewForm
from .models import Production, Review, Show, Booking


@require_GET
def catalog(request):
    films = Production.objects.annotate(average_rating=Avg('reviews__rating'))
    films = films.order_by('title', 'id')
    kind = request.GET.get('kind', '')
    genre = request.GET.get('genre', '')
    if kind:
        films = films.filter(kind=kind)
    if genre:
        films = films.filter(genre=genre)
    genres = Production.objects.values_list('genre', flat=True).distinct().order_by('genre')
    data = {'films': films, 'genres': genres, 'kind': kind, 'genre': genre}
    return render(request, 'movies/catalog.html', data)


@require_GET
def detail(request, pk):
    film = get_object_or_404(Production, pk=pk)
    review = None
    if request.user.is_authenticated:
        review = film.reviews.filter(user=request.user).first()
    form = ReviewForm(instance=review)
    reviews = film.reviews.select_related('user')
    data = {
        'film': film, 'reviews': reviews, 'average': film.average(), 'form': form,
        'shows_ready': True, 'shows': show_list(request.user, film.shows.all()),
    }
    return render(request, 'movies/detail.html', data)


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
        return redirect('detail', pk=film.pk)
    reviews = film.reviews.select_related('user')
    data = {
        'film': film, 'reviews': reviews, 'average': film.average(), 'form': form,
        'shows_ready': True, 'shows': show_list(request.user, film.shows.all()),
    }
    return render(request, 'movies/detail.html', data, status=400)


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
    form = UserCreationForm()
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('profile')
    return render(request, 'registration/register.html', {'form': form})


@login_required
@require_GET
def profile(request):
    reviews = request.user.reviews.select_related('production')
    return render(request, 'movies/profile.html', {
        'reviews': reviews, 'shows_ready': True,
        'my_shows': show_list(request.user, Show.objects.filter(bookings__user=request.user)),
    })


def show_list(user, shows):
    joined = set()
    if user.is_authenticated:
        joined = set(user.bookings.values_list('show_id', flat=True))
    shows = shows.select_related('film').annotate(total=Count('bookings'))
    now = timezone.now()
    for show in shows:
        show.free = max(0, show.seats - show.total)
        show.joined = show.pk in joined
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
            messages.success(request, 'Zapisano na seans.')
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
