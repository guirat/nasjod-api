from django.contrib.gis.forms import OSMWidget


class AdminMapWidget(OSMWidget):
    template_name = 'gis/admin/custom_osm.html'
    default_lon = 10.18
    default_lat = 36.8
    default_zoom = 7
