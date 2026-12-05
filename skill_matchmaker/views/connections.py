from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Case, Count, OuterRef, Q, Subquery, Value, When
from django.db.models.functions import Coalesce
from django.shortcuts import redirect
from django.views import View
from django.views.generic import TemplateView
from django.views.generic.detail import SingleObjectMixin

from ..models import Connection, User, UserSkill


class ConnectView(LoginRequiredMixin, SingleObjectMixin, View):
    """Sends a connection request from the logged-in user to a member."""

    model = User

    def post(self, request, *args, **kwargs):
        member = self.get_object()  # 404 if the member doesn't exist

        # Checking first avoids an IntegrityError page; the DB constraints are the backstop
        if member != request.user and not Connection.objects.between(request.user, member).exists():
            Connection.objects.create(from_user=request.user, to_user=member)

        return redirect(member)


class ConnectionsView(LoginRequiredMixin, TemplateView):
    """Lists pending requests sent to the logged-in user, then the people they're connected to."""

    template_name = "skill_matchmaker/connections.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        context["requests"] = Connection.objects.requests_to(user).select_related("from_user")
        connections = (
            Connection.objects.accepted().involving(user).select_related("from_user", "to_user")
        )
        # Templates cannot call other_user(user), so build the list of people here
        context["connected_users"] = [c.other_user(user) for c in connections]

        return context


class RecommendedConnectionsView(LoginRequiredMixin, TemplateView):
    """Ranks members with complementary skills, then by accepted mutual connections."""

    template_name = "skill_matchmaker/recommended_connections.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        skills = user.skills.all()
        context["has_skills"] = skills.exists()
        if not context["has_skills"]:
            return context

        matching_skills = Q(
            skills__skill_type=UserSkill.SkillType.OFFERED,
            skills__skill_id__in=skills.sought().values("skill_id"),
        ) | Q(
            skills__skill_type=UserSkill.SkillType.SOUGHT,
            skills__skill_id__in=skills.offered().values("skill_id"),
        )
        connections = Connection.objects.involving(user).annotate(
            other_id=Case(When(from_user=user, then="to_user_id"), default="from_user_id")
        )
        connected_ids = connections.accepted().values("other_id")
        mutual_counts = (
            Connection.objects.accepted()
            .filter(
                Q(from_user=OuterRef("pk"), to_user__in=connected_ids)
                | Q(to_user=OuterRef("pk"), from_user__in=connected_ids)
            )
            .order_by()
            # Group all matching rows together so the subquery returns a single count.
            .annotate(group=Value(1))
            .values("group")
            .annotate(total=Count("pk"))
            .values("total")
        )
        context["members"] = (
            User.objects.filter(is_active=True)
            .exclude(pk=user.pk)
            .exclude(pk__in=connections.values("other_id"))
            .filter(matching_skills)
            .annotate(
                match_count=Count("skills__skill", distinct=True),
                mutual_count=Coalesce(Subquery(mutual_counts), 0),
            )
            .order_by("-match_count", "-mutual_count", "pk")
        )
        return context


class AcceptConnectionView(LoginRequiredMixin, SingleObjectMixin, View):
    """Accepts a pending request sent to the logged-in user. Only allows POST."""

    def get_queryset(self):
        # get_object() looks up the URL's pk only in these rows, so other requests return 404
        return Connection.objects.requests_to(self.request.user)

    def post(self, request, *args, **kwargs):
        self.get_object().accept()
        return redirect("connections")


class DenyConnectionView(LoginRequiredMixin, SingleObjectMixin, View):
    """Denies a pending request sent to the logged-in user. Only allows POST."""

    def get_queryset(self):
        # get_object() looks up the URL's pk only in these rows, so other requests return 404
        return Connection.objects.requests_to(self.request.user)

    def post(self, request, *args, **kwargs):
        self.get_object().deny()
        return redirect("connections")
