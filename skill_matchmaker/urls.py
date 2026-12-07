# URL configuration:
# map browser paths to Django views and give each route a reusable URL name.
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeDoneView,
    PasswordChangeView,
)
from django.urls import path
from django.views.generic import TemplateView

from .forms.accounts import LoginForm
from .views import (
    AccountSettingsView,
    ConfirmEmailChangeView,
    EmailChangeView,
    RemoveSkillView,
    SkillsView,
)
from .views.accounts import DeleteAccountView, RegisterView
from .views.activation import ActivateView, ResendActivationView
from .views.connections import (
    AcceptConnectionView,
    ConnectionsView,
    ConnectView,
    DenyConnectionView,
    RecommendedConnectionsView,
)
from .views.event_requests import DismissEventRequestView, EventRequestsView
from .views.events import EventCreateView, EventUpdateView, RSVPView
from .views.home import HomeView
from .views.members import MemberProfileView, RequestEventView
from .views.messages import MessageConnectionView
from .views.posts import (
    PostCreateView,
    PostDeleteView,
    PostDetailView,
    PostUpdateView,
    ReplyView,
    ReviewEventView,
)
from .views.reactions import CommentReactView, ReactView
from .views.search import SearchMembersView, SearchPostsView, SearchView

urlpatterns = [
    # The root URL displays the authenticated user's home page.
    path("", HomeView.as_view(), name="home"),
    path("members/<int:pk>/", MemberProfileView.as_view(), name="member_profile"),
    path("members/<int:pk>/connect/", ConnectView.as_view(), name="connect"),
    path("members/<int:pk>/request-event/", RequestEventView.as_view(), name="request_event"),
    path("connections/", ConnectionsView.as_view(), name="connections"),
    # Conversation access is checked in the view against an accepted connection.
    path(
        "connections/<int:pk>/messages/",
        MessageConnectionView.as_view(),
        name="message_connection",
    ),
    path(
        "connections/recommended/",
        RecommendedConnectionsView.as_view(),
        name="recommended_connections",
    ),
    # Search tabs share the same query and filter parameters.
    path("search/", SearchView.as_view(), name="search"),
    path("search/members/", SearchMembersView.as_view(), name="search_members"),
    path("search/posts/", SearchPostsView.as_view(), name="search_posts"),
    path("connections/<int:pk>/accept/", AcceptConnectionView.as_view(), name="accept_connection"),
    path("connections/<int:pk>/deny/", DenyConnectionView.as_view(), name="deny_connection"),
    path("event-requests/", EventRequestsView.as_view(), name="event_requests"),
    path(
        "event-requests/<int:pk>/dismiss/",
        DismissEventRequestView.as_view(),
        name="dismiss_event_request",
    ),
    path("posts/new/", PostCreateView.as_view(), name="create_post"),
    # The detail route supports reading a post and its discussion; deletion has a separate confirmation route.
    path("posts/<int:pk>/", PostDetailView.as_view(), name="post_detail"),
    path("posts/<int:pk>/delete/", PostDeleteView.as_view(), name="delete_post"),
    path("posts/<int:pk>/edit/", PostUpdateView.as_view(), name="edit_post"),
    path("posts/<int:pk>/react", ReactView.as_view(), name="react"),
    path("events/new/", EventCreateView.as_view(), name="create_event"),
    path("events/<int:pk>/edit/", EventUpdateView.as_view(), name="edit_event"),
    path("events/<int:pk>/rsvp/", RSVPView.as_view(), name="rsvp"),
    path("events/<int:pk>/review/", ReviewEventView.as_view(), name="review_event"),
    path(
        "posts/<int:pk>/comments/<int:comment_pk>/reply/",
        ReplyView.as_view(),
        name="reply_comment",
    ),
    path("comments/<int:pk>/react/", CommentReactView.as_view(), name="react_comment"),
    path("accounts/register/", RegisterView.as_view(), name="register"),
    path("accounts/activate/resend/", ResendActivationView.as_view(), name="resend_activation"),
    path("accounts/activate/<uidb64>/<token>/", ActivateView.as_view(), name="activate"),
    path(
        "accounts/check-email/",
        TemplateView.as_view(template_name="skill_matchmaker/check_email.html"),
        name="check_email",
    ),
    path(
        "accounts/login/",
        LoginView.as_view(
            template_name="skill_matchmaker/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    # Django's LogoutView ends the session and only accepts POST requests.
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path(
        "accounts/settings/",
        AccountSettingsView.as_view(),
        name="account_settings",
    ),
    path("accounts/email/", EmailChangeView.as_view(), name="change_email"),
    path(
        "accounts/email/confirm/<token>/",
        ConfirmEmailChangeView.as_view(),
        name="confirm_email_change",
    ),
    path("accounts/delete/", DeleteAccountView.as_view(), name="delete_account"),
    path(
        "accounts/deleted/",
        TemplateView.as_view(template_name="skill_matchmaker/account_deleted.html"),
        name="account_deleted",
    ),
    path(
        "accounts/password/",
        PasswordChangeView.as_view(template_name="skill_matchmaker/password_change.html"),
        name="password_change",
    ),
    path(
        "accounts/password/done/",
        PasswordChangeDoneView.as_view(template_name="skill_matchmaker/password_change_done.html"),
        name="password_change_done",
    ),
    path(
        "accounts/skills/",
        SkillsView.as_view(),
        name="skills",
    ),
    path(
        "accounts/skills/<int:pk>/remove/",
        RemoveSkillView.as_view(),
        name="remove_skill",
    ),
]
