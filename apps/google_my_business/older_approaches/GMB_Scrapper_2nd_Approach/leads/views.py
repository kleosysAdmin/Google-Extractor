from rest_framework import generics
from .models import BusinessLead
from .serializers import BusinessLeadSerializer

class BusinessLeadList(generics.ListAPIView):
    queryset = BusinessLead.objects.all()
    serializer_class = BusinessLeadSerializer