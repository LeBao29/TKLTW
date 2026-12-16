from django import forms


class PrivateProfileImageInput(forms.ClearableFileInput):
    """Render existing private images without calling FieldFile.url."""

    template_name = "students/widgets/private_profile_image.html"

    def is_initial(self, value):
        return bool(value and getattr(value, "name", None))
