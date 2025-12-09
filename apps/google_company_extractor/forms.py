from django import forms
from django.core.validators import FileExtensionValidator

class CompanySearchForm(forms.Form):
    """
    A form for performing a single company search.
    It takes a company name and the maximum number of search results to fetch.
    """
    company_name = forms.CharField(
        label="Company name", 
        max_length=512, 
        widget=forms.TextInput(attrs={'placeholder': 'e.g. Tata Consultancy Services'})
    )
    max_results = forms.IntegerField(
        label="Max search results", 
        initial=50, 
        min_value=1, 
        max_value=200
    )

class BulkCompanySearchForm(forms.Form):
    """
    A form for initiating a bulk search by uploading a file.
    It accepts a .csv or .xlsx file containing company names and allows specifying
    the number of search results to fetch for each company.
    """
    company_file = forms.FileField(
        label="Upload Company File (.csv or .xlsx)",
        validators=[FileExtensionValidator(allowed_extensions=['csv', 'xlsx'])]
    )
    max_results_bulk = forms.IntegerField(
        label="Max search results (per company)",
        initial=25,
        min_value=1,
        max_value=100
    )