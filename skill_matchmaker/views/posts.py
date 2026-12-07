from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, UpdateView
from django.views.generic.edit import FormMixin

from ..forms.comments import CommentForm, ReplyForm
from ..forms.posts import PostForm
from ..forms.reviews import ReviewForm
from ..models import Comment, Event, Post


class PostDetailView(LoginRequiredMixin, FormMixin, DetailView):
    """Show a post, its discussion and reactions, plus event details when applicable."""

    model = Post
    form_class = CommentForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["reaction_list"] = self.object.reaction_summary(self.request.user)
        context["share_url"] = self.request.build_absolute_uri(self.object.get_absolute_url())

        # Events are posts too, so check whether this post is an event
        event = Event.objects.filter(pk=self.object.pk).first()
        if event is not None:
            context["event"] = event
            context["rsvps"] = event.rsvps.select_related("user")
            context["has_rsvped"] = event.rsvps.filter(user=self.request.user).exists()
            context["my_review"] = event.reviews.filter(reviewer=self.request.user).first()
            context["can_review"] = event.can_be_reviewed_by(self.request.user)
            # ReviewEventView passes in a form with errors; otherwise start with an empty one
            context["review_form"] = kwargs.get("review_form") or ReviewForm()

        context["reaction_next_url"] = self.object.get_absolute_url()
        reply_target = getattr(self, "reply_target", None)
        bound_reply = context["form"] if reply_target else None
        if reply_target:
            context["form"] = CommentForm()
        open_thread = (
            str(reply_target.parent_id or reply_target.pk)
            if reply_target
            else self.request.GET.get("thread")
        )
        comments = list(self.object.comments.select_related("author").prefetch_related("reactions"))
        by_id = {comment.pk: comment for comment in comments}
        for comment in comments:
            comment.thread_replies = []
            comment.thread_open = str(comment.pk) == open_thread
            comment.reaction_list = comment.reaction_summary(self.request.user)
            comment.reply_form = (
                bound_reply
                if reply_target and comment.pk == reply_target.pk
                else ReplyForm(auto_id=f"id_reply_{comment.pk}_%s")
            )
        for comment in comments:
            if comment.parent_id:
                by_id[comment.parent_id].thread_replies.append(comment)
        context["comments"] = [comment for comment in comments if comment.parent_id is None]
        return context

    def post(self, request, *args, **kwargs):
        # DetailView only handles GET, so load the post before handling the comment form
        self.object = self.get_object()
        form = self.get_form()
        if form.is_valid():
            return self.form_valid(form)
        return self.form_invalid(form)

    def form_valid(self, form):
        self.saved_comment = self.save_comment(form.cleaned_data["content"])
        return super().form_valid(form)

    def save_comment(self, content):
        return self.object.add_comment(self.request.user, content)

    def get_success_url(self):
        # Redirecting means refreshing the page won't post the comment twice
        if self.saved_comment.parent_id:
            return self.saved_comment.get_absolute_url()
        return self.object.get_absolute_url()


class ReviewEventView(PostDetailView):
    """Saves a review of an event's host. Only allows POST."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        event = get_object_or_404(Event, pk=self.object.pk)  # 404 if the post isn't an event

        if not event.can_be_reviewed_by(request.user):
            return HttpResponseForbidden()

        form = ReviewForm(request.POST)
        if not form.is_valid():
            # Show the event page again with the review form's errors
            return self.render_to_response(self.get_context_data(review_form=form))

        form.instance.event = event
        form.instance.reviewer = request.user
        form.save()
        return redirect(event)

    def get_form(self, form_class=None):
        # Keep the comment form empty, since this view only handles the review form
        return self.get_form_class()()


class ReplyView(PostDetailView):
    """Adds a reply under the original top-level comment, even when replying to a reply."""

    form_class = ReplyForm
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        self.reply_target = get_object_or_404(
            Comment.objects.select_related("parent"),
            pk=kwargs["comment_pk"],
            post_id=kwargs["pk"],
        )
        return super().post(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["auto_id"] = f"id_reply_{self.reply_target.pk}_%s"
        return kwargs

    def save_comment(self, content):
        return self.object.add_reply(self.reply_target, self.request.user, content)


class PostDeleteView(LoginRequiredMixin, DeleteView):
    """Allow only the post author to confirm deletion of their post or event."""

    model = Post
    success_url = reverse_lazy("home")

    def get_queryset(self):
        return Post.objects.filter(author=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["event"] = Event.objects.filter(pk=self.object.pk).first()
        return context


class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    success_url = reverse_lazy("home")

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class PostUpdateView(LoginRequiredMixin, UpdateView):
    model = Post
    form_class = PostForm

    def get_queryset(self):
        return Post.objects.filter(author=self.request.user)
