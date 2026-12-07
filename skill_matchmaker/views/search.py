"""Authenticated search pages with shared query handling and tab-specific filters."""

from abc import ABC, abstractmethod
from datetime import timedelta
from urllib.parse import urlencode

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Avg, QuerySet
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import ListView

from ..models import CampusLocation, Post, Skill, User


def _filter_params(request) -> dict[str, str]:
    """Normalize filter keys and discard unsupported date and rating options."""
    skill = request.GET.get("skill") or request.GET.get("skill_id")
    date = request.GET.get("date") or request.GET.get("date_range")
    location = request.GET.get("location") or request.GET.get("location_id")
    filters = {}
    if skill:
        filters["skill"] = skill
    if date in {"day", "week", "month"}:
        filters["date"] = date
    if location:
        filters["location"] = location
    reputation = request.GET.get("reputation")
    if reputation in {"1", "2", "3", "4", "5"}:
        filters["reputation"] = reputation
    return filters


class _SearchTab(ABC):
    """One tab of search results. Views and the tab bar depend only on this interface."""

    label: str
    url_name: str

    @abstractmethod
    def results(self, query: str, user, filters=None) -> QuerySet: ...

    def url(self, query: str, filters=None) -> str:
        params = {"q": query}
        params.update(filters or {})
        return f"{reverse(self.url_name)}?{urlencode(params)}"


class _MemberTab(_SearchTab):
    """Filter members by name, skills, and their average event-host rating."""

    label = "Members"
    url_name = "search_members"

    def results(self, query: str, user, filters=None) -> QuerySet:
        filters = filters or {}
        members = (
            User.objects.search_by_name(query)
            if query
            else User.objects.filter(is_active=True)
        )
        members = members.exclude(pk=user.pk)

        skill_id = filters.get("skill")
        if skill_id:
            members = members.filter(skills__skill_id=skill_id)

        reputation = filters.get("reputation")
        if reputation:
            # Compare the minimum against each member's average event rating.
            members = members.annotate(
                host_rating=Avg("posts__event__reviews__rating")
            ).filter(host_rating__gte=int(reputation))

        return members.distinct().order_by("last_name", "first_name", "pk")


class _PostTab(_SearchTab):
    """Filter posts by title, the author's skills, date, and event location."""

    label = "Posts"
    url_name = "search_posts"

    def results(self, query: str, user, filters=None) -> QuerySet:
        # pk breaks ties so a post can't show up on two pages
        filters = filters or {}
        posts = (
            Post.objects.all().select_related("author")
            if not query
            else Post.objects.search_by_title(query).select_related("author")
        )

        skill_id = filters.get("skill")
        if skill_id:
            posts = posts.filter(author__skills__skill_id=skill_id).distinct()

        date_range = filters.get("date")
        if date_range in {"day", "week", "month"}:
            periods = {"day": 1, "week": 7, "month": 30}
            posts = posts.filter(created_at__gte=timezone.now() - timedelta(days=periods[date_range]))

        location_id = filters.get("location")
        if location_id:
            posts = posts.filter(event__location_id=location_id).distinct()

        return posts.order_by("-created_at", "-pk")


_MEMBERS = _MemberTab()
_POSTS = _PostTab()
# The first tab is the default
_TABS = (_MEMBERS, _POSTS)


class SearchResultsView(LoginRequiredMixin, ListView):
    """List one tab's results and preserve the query and filters across both tabs."""

    tab: _SearchTab
    paginate_by = 20

    @property
    def query(self) -> str:
        return self.request.GET.get("q", "").strip()

    @property
    def filters(self) -> dict[str, str]:
        return _filter_params(self.request)

    def get_queryset(self):
        return self.tab.results(self.query, self.request.user, self.filters)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = self.query
        context["filters"] = self.filters
        context["skills"] = Skill.objects.all()
        context["locations"] = CampusLocation.objects.all()
        context["tabs"] = [
            {
                "label": tab.label,
                "url": tab.url(self.query, self.filters),
                "count": tab.results(self.query, self.request.user, self.filters).count(),
                "is_current": tab.url_name == self.tab.url_name,
            }
            for tab in _TABS
        ]
        return context


class SearchMembersView(SearchResultsView):
    tab = _MEMBERS
    context_object_name = "members"
    template_name = "skill_matchmaker/search_members.html"


class SearchPostsView(SearchResultsView):
    tab = _POSTS
    context_object_name = "posts"
    template_name = "skill_matchmaker/search_posts.html"


class SearchView(LoginRequiredMixin, View):
    """Opens the first tab with results, or the default tab when none have any."""

    def get(self, request):
        query = request.GET.get("q", "").strip()
        filters = _filter_params(request)
        tab = self._first_tab_with_results(query, request.user, filters)
        return redirect(tab.url(query, filters))

    def _first_tab_with_results(self, query: str, user, filters) -> _SearchTab:
        # Search for the first tab with results
        for tab in _TABS:
            if tab.results(query, user, filters).exists():
                return tab
        # No tab has results, return the first tab
        return _TABS[0]
