from django.http import HttpResponse, HttpResponseNotFound


class DemoBoundary:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if path.startswith(("/api/requests", "/integrations/", "/api/push-enrollment", "/uploads/")):
            return HttpResponseNotFound()
        if request.method not in ("GET", "HEAD", "OPTIONS") and not path.startswith(("/store/request/", "/cart/add/", "/cart/remove/", "/cart/hold/", "/checkout/", "/api/quote", "/login/", "/register/", "/logout/", "/favourite/")):
            return HttpResponse("Submissions are paused in this demo.", status=403)
        return self.get_response(request)
