from django.http import JsonResponse


def handler404(request, exception):
    return JsonResponse(
        {"detail": "Not found.", "code": "not_found"},
        status=404,
    )