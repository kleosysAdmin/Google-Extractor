from django import forms

class ScrapeForm(forms.Form):
    query = forms.CharField(label='Search Query', max_length=100)