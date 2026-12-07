from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.http import Http404
from django.urls import reverse
from django.views.generic import DetailView
from django.views.generic.edit import FormMixin

from ..forms.messages import MessageForm
from ..models import Connection, Message, User


class MessageConnectionView(LoginRequiredMixin, FormMixin, DetailView):
    """Shows and sends messages to an accepted connection."""

    model = User
    context_object_name = "recipient"
    form_class = MessageForm
    template_name = "skill_matchmaker/messages.html"

    def get_queryset(self):
        return User.objects.filter(is_active=True)

    def get_object(self, queryset=None):
        recipient = super().get_object(queryset)
        if (
            recipient == self.request.user
            or not Connection.objects.accepted().between(self.request.user, recipient).exists()
        ):
            raise Http404
        return recipient

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["messages"] = (
            Message.objects.filter(
                Q(sender=self.request.user, recipient=self.object)
                | Q(sender=self.object, recipient=self.request.user)
            )
            .select_related("sender", "recipient")
            .order_by("created_at", "pk")
        )
        return context

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form = self.get_form()
        if form.is_valid():
            form.instance.sender = request.user
            form.instance.recipient = self.object
            form.save()
            return self.form_valid(form)
        return self.form_invalid(form)

    def get_success_url(self):
        return reverse("message_connection", args=[self.object.pk])
