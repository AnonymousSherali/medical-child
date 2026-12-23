from django.core.management.base import BaseCommand

from apps.analytics.models import Statistics


class Command(BaseCommand):
    help = "Bugungi umumiy ko'rsatkichlarni saqlaydi. Har kuni kechqurun ishga tushiring (cron / Task Scheduler)."

    def handle(self, *args, **options):
        stat = Statistics.collect()
        self.stdout.write(self.style.SUCCESS(f'{stat} saqlandi'))
