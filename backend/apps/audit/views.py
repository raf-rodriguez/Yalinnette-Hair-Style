from django.db.models import Q
from rest_framework import generics, serializers

from apps.common.permissions import IsSuperAdmin

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = ["id", "timestamp", "actor_email", "action", "resource_type", "resource_id", "result", "ip_address",
                  "user_agent", "correlation_id", "changes"]


class AuditLogListView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = AuditLogSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = AuditLog.objects.all()
        if p.get("action"):
            qs = qs.filter(action__startswith=p["action"])
        if p.get("result"):
            qs = qs.filter(result=p["result"])
        if p.get("actor"):
            qs = qs.filter(actor_email__icontains=p["actor"])
        if p.get("date_from"):
            qs = qs.filter(timestamp__date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(timestamp__date__lte=p["date_to"])
        if p.get("search"):
            t = p["search"][:100]
            qs = qs.filter(Q(resource_id__icontains=t) | Q(correlation_id__icontains=t) | Q(action__icontains=t))
        return qs
