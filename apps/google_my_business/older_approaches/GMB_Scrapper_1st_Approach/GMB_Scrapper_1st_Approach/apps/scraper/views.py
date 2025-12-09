import json 
from django.http import JsonResponse, HttpResponse 
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from .forms import ScrapeForm
from .services import scrape_gmb

def scrape_view(request):
    if request.method == 'POST':
        form = ScrapeForm(request.POST)
        if form.is_valid():
            query = form.cleaned_data['query']
            scrape_gmb(query)
            return HttpResponse("Scraping initiated. Check your database for results.")
    else:
        form = ScrapeForm()
    return render(request, 'scraper/scrape.html', {'form': form})

def scrape(request):
    return render(request,'scraper/gmbscrape.html')

@csrf_exempt
def start_scrape_task(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            query = data.get('query')

            if not query:
                return JsonResponse({'status': 'error', 'message': 'Query cannot be empty.'}, status=400)

            print(f"Starting scraping for query: {query}")
            scrape_gmb(query) 
            print("Scraping finished.")

            return JsonResponse({'status': 'success', 'message': 'Scraping completed successfully.'})

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
    
    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'}, status=405)