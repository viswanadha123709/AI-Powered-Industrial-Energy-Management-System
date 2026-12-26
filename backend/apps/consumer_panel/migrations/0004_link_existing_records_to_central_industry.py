from django.db import migrations


def link_existing_to_central_industry(apps, schema_editor):
    Industry = apps.get_model("accounts", "Industry")
    Customer = apps.get_model("accounts", "Customer")
    Device = apps.get_model("consumer_panel", "Device")

    central_industry = Industry.objects.order_by("id").first()
    if central_industry is None:
        return

    Customer.objects.filter(industry__isnull=True).update(industry=central_industry)
    # Keep existing devices pending approval; do not auto-approve them.
    Device.objects.filter(industry__isnull=True).update(industry=central_industry)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_customer_industry"),
        ("consumer_panel", "0003_device_approval_status_device_approved_at_and_more"),
    ]

    operations = [
        migrations.RunPython(
            link_existing_to_central_industry,
            migrations.RunPython.noop,
        ),
    ]
