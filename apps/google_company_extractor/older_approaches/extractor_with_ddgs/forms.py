
from django import forms

class CompanySearchForm(forms.Form):
    company_name = forms.CharField(label="Company name", max_length=512, widget=forms.TextInput(attrs={'placeholder': 'e.g. Acme Pvt Ltd'}))
    max_results = forms.IntegerField(label="Max search results", initial=50, min_value=1, max_value=200)

class BulkCompanySearchForm(forms.Form):
    company_names = forms.CharField(
        label="Company names (one per line)",
        widget=forms.Textarea(attrs={'placeholder': 'e.g. Acme Pvt Ltd\nAnother Corp\nThird Inc', 'rows': 10})
    )
    max_results_bulk = forms.IntegerField(
        label="Max search results (per company)",
        initial=25,
        min_value=1,
        max_value=100
    )