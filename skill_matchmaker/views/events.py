from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.views import View
from django.views.generic import CreateView, UpdateView
from django.views.generic.detail import SingleObjectMixin

from ..forms.events import EventForm
from ..models import RSVP, Event, Skill, UserSkill


class EventCreateView(LoginRequiredMixin, CreateView):
    """Lets a user host an event for one of the skills they teach."""

    model = Event
    form_class = EventForm

    def dispatch(self, request, *args, **kwargs):
        # An event teaches one of the host's skills, so they add one first
        if request.user.is_authenticated and not request.user.skills.offered().exists():
            return redirect("skills")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        # Event requests link here with the requested skill
        return {"skill": self.request.GET.get("skill")}

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["skill"].queryset = Skill.objects.filter(
            user_skills__user=self.request.user,
            user_skills__skill_type=UserSkill.SkillType.OFFERED,
        )
        return form

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class EventUpdateView(LoginRequiredMixin, UpdateView):
    """Lets the host edit the event, then returns to its post page."""

    model = Event
    form_class = EventForm

    def get_queryset(self):
        return Event.objects.filter(author=self.request.user)


class RSVPView(LoginRequiredMixin, SingleObjectMixin, View):
    """RSVPs the logged-in user to an event, or cancels their RSVP."""

    model = Event

    def post(self, request, *args, **kwargs):
        event = self.get_object()  # 404 if the event doesn't exist

        # The host is going to their own event, so they can't RSVP
        if event.author == request.user:
            return HttpResponseForbidden()

        # RSVPs close when the event starts. The page shows that they're closed.
        if not event.has_started():
            RSVP.toggle(event, request.user)

        return redirect(event)
