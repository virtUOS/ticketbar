# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializer for organizer folders (the tree behind the public start page)."""
from rest_framework import serializers

from organizers.folders import check_parent
from organizers.models import OrganizerFolder


class FolderSerializer(serializers.ModelSerializer):
    """``children_count`` / ``organizers_count`` come from the view's annotations."""

    children_count = serializers.IntegerField(read_only=True)
    organizers_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = OrganizerFolder
        fields = ["id", "name", "slug", "parent", "children_count", "organizers_count"]

    def validate(self, attrs):
        if "parent" in attrs:
            code = check_parent(self.instance, attrs["parent"])
            if code:
                raise serializers.ValidationError({"parent": [
                    serializers.ErrorDetail(code, code=code)
                ]})
        return attrs
