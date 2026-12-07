from django.forms import ModelForm

from ..models import Message


class MessageForm(ModelForm):
    """Lets a user write a message to a connection."""

    class Meta:
        model = Message
        fields = ["content"]
        error_messages = {"content": {"required": "Enter a message"}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["content"].widget.attrs["rows"] = 3
