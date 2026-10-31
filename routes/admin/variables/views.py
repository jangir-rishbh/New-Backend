from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from middlewares.require_admin import IsAdminUserStrict
from db.models import Variable, VariableValue

class AdminVariableListView(APIView):
    permission_classes = [IsAdminUserStrict]

    def get(self, request):
        vars_qs = Variable.objects.all().prefetch_related("values")
        data = []
        for v in vars_qs:
            vals = [{"id": val.id, "label": val.label, "sortOrder": val.sort_order} for val in v.values.all()]
            data.append({"id": v.id, "name": v.name, "values": vals})
        return Response({"success": True, "data": data}, status=status.HTTP_200_OK)

    def post(self, request):
        body = request.data or {}
        name = body.get("name", "").strip()
        if not name: return Response({"success": False, "message": "Variable name required."}, status=status.HTTP_400_BAD_REQUEST)
        v = Variable.objects.create(name=name)
        for val in body.get("values", []):
            VariableValue.objects.create(variable=v, label=val.get("label"), sort_order=val.get("sortOrder", 0))
        return Response({"success": True, "data": {"id": v.id, "name": v.name}}, status=status.HTTP_201_CREATED)

class AdminVariableDetailView(APIView):
    permission_classes = [IsAdminUserStrict]

    def put(self, request, pk):
        v = Variable.objects.filter(id=pk).first()
        if not v: return Response({"success": False, "message": "Variable not found."}, status=status.HTTP_404_NOT_FOUND)
        body = request.data or {}
        if "name" in body: v.name = body["name"]; v.save()
        if "values" in body:
            v.values.all().delete()
            for val in body["values"]:
                VariableValue.objects.create(variable=v, label=val.get("label"), sort_order=val.get("sortOrder", 0))
        return Response({"success": True, "message": "Variable updated."}, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        v = Variable.objects.filter(id=pk).first()
        if not v: return Response({"success": False, "message": "Variable not found."}, status=status.HTTP_404_NOT_FOUND)
        v.delete()
        return Response({"success": True, "message": "Variable deleted."}, status=status.HTTP_200_OK)

