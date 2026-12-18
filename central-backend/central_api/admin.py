from django.contrib import admin
from .models import HL7FHIR, Patient, Diagnosis, AdministrationSchedule, PatientAgeClassification, PatientEncounter

admin.site.register({Patient})
admin.site.register({HL7FHIR})
admin.site.register({Diagnosis})
admin.site.register({AdministrationSchedule})
admin.site.register({PatientAgeClassification})
admin.site.register({PatientEncounter})
# Register your models here.


from .models import Kit


@admin.register(Kit)
class KitAdmin(admin.ModelAdmin):
    list_display = ("kit_id", "name", "organization", "status", "registered_at", "last_upload_at")
    list_filter = ("status",)
    search_fields = ("kit_id", "name")
    readonly_fields = ("kit_id", "registered_at", "updated_at", "last_upload_at")
