"""Texts of the area ``product``: the one table of the products' names.

A product of a producer has an entry ``<producer>_<product>`` (a hyphen written ``_``):
its English name and its Polish one, which every view, the command line and the exports
show (``archiwista.product_names``). The Polish names are those of the producer's
catalog, without its technical notes; ``tests/contract/test_product_names.py`` fails for
a product of an installed producer without an entry. The entries ``variant_…`` are the
words by which Kartograf tells the variants of a product apart.
"""

from archiwista.messages import Text

MESSAGES = {
    "kartograf_nmt": Text("Digital terrain model", "Numeryczny model terenu"),
    "kartograf_nmpt": Text("Digital surface model", "Numeryczny model pokrycia terenu"),
    "kartograf_laz": Text("LIDAR point cloud", "Chmura punktów LIDAR"),
    "kartograf_contours": Text("Contour lines", "Warstwice"),
    "kartograf_orto": Text("Orthophoto", "Ortofotomapa"),
    "kartograf_intensity": Text("LIDAR intensity images", "Obrazy intensywności LIDAR"),
    "kartograf_true_orto": Text("True orthophoto", "Prawdziwa ortofotomapa"),
    "kartograf_oblique_orto": Text("Oblique orthophoto", "Ortofotomapa ukośna"),
    "kartograf_bdot10k": Text(
        "Topographic object database BDOT10k",
        "Baza danych obiektów topograficznych BDOT10k",
    ),
    "kartograf_bdoo": Text(
        "General geographic object database BDOO",
        "Baza danych obiektów ogólnogeograficznych BDOO",
    ),
    "kartograf_corine": Text("CORINE land cover", "Pokrycie terenu CORINE"),
    "kartograf_zabaged": Text(
        "Basic geographic database of Czechia ZABAGED",
        "Podstawowa baza danych geograficznych Czech ZABAGED",
    ),
    "kartograf_data50": Text(
        "Geographic model of Czechia 1:50 000 (Data50)",
        "Model geograficzny Czech 1:50 000 (Data50)",
    ),
    "kartograf_data250": Text(
        "Geographic model of Czechia 1:250 000 (Data250)",
        "Model geograficzny Czech 1:250 000 (Data250)",
    ),
    "kartograf_soil": Text("Soil properties SoilGrids", "Właściwości gleb SoilGrids"),
    "kartograf_hsg": Text("Hydrologic soil groups", "Grupy hydrologiczne gleb"),
    "kartograf_admin": Text("Administrative boundaries", "Granice administracyjne"),
    "kartograf_addresses": Text(
        "Address points and streets", "Punkty adresowe i ulice"
    ),
    "kartograf_special": Text("Special boundaries", "Granice specjalne"),
    "kartograf_geomorphology": Text(
        "Geomorphological units", "Jednostki geomorfologiczne"
    ),
    "kartograf_map": Text("Cadastral map", "Mapa ewidencyjna"),
    "kartograf_prices": Text(
        "Register of real estate prices", "Rejestr cen nieruchomości"
    ),
    "kartograf_buildings": Text("3D building models", "Modele 3D budynków"),
    "kartograf_mesh": Text("3D city mesh models", "Siatkowe modele 3D miast"),
    "kartograf_trees": Text("3D tree models", "Modele 3D drzew"),
    "kartograf_network": Text("Hydrographic network", "Sieć hydrograficzna"),
    "kartograf_pgw": Text("Water management plans", "Plany gospodarowania wodami"),
    "kartograf_camels": Text(
        "Catchments and gauges CAMELS-PL", "Zlewnie i wodowskazy CAMELS-PL"
    ),
    "kartograf_geographic": Text("Geographic names", "Nazwy geograficzne"),
    "kartograf_world": Text(
        "Polish geographic names of the world", "Polskie nazwy geograficzne świata"
    ),
    "kartograf_topographic": Text("Topographic maps", "Mapy topograficzne"),
    "kartograf_control": Text("Geodetic control", "Osnowa geodezyjna"),
    "kartograf_geoid": Text("Quasi-geoid model", "Model quasi-geoidy"),
    "kartograf_bathymetry": Text(
        "Depths of the European seas", "Głębokości mórz Europy"
    ),
    "kartograf_coastline": Text("Coastline of Europe", "Linia brzegowa Europy"),
    "obserwator_hydro": Text("Hydrological stations", "Stacje hydrologiczne"),
    "obserwator_meteo": Text("Meteorological stations", "Stacje meteorologiczne"),
    "obserwator_groundwater": Text(
        "Hydrogeological stations", "Stacje hydrogeologiczne"
    ),
    "obserwator_sea": Text("Oceanographic stations", "Stacje oceanograficzne"),
    "obserwator_stations": Text("Station catalog", "Katalog stacji"),
    "obserwator_analyses": Text("Station analyses", "Analizy stacji"),
    "obserwator_imgw_pmaxtp": Text(
        "Maximum probable precipitation PMAXTP", "Opady maksymalne PMAXTP"
    ),
    "obserwator_gdanskiewody_station_list": Text(
        "Station list of Gdańskie Wody", "Wykaz stacji Gdańskich Wód"
    ),
    "obserwator_gdanskiewody_measurements": Text(
        "Hourly measurements of Gdańskie Wody", "Pomiary godzinowe Gdańskich Wód"
    ),
    "variant_bdod": Text("bulk density", "gęstość objętościowa"),
    "variant_cec": Text("cation exchange capacity", "pojemność wymiany kationów"),
    "variant_cfvo": Text("coarse fragments", "frakcja szkieletowa"),
    "variant_clay": Text("clay", "zawartość iłu"),
    "variant_nitrogen": Text("nitrogen", "azot całkowity"),
    "variant_ocd": Text("organic carbon density", "gęstość węgla organicznego"),
    "variant_ocs": Text("organic carbon stock", "zasób węgla organicznego"),
    "variant_phh2o": Text("soil reaction", "odczyn gleby"),
    "variant_sand": Text("sand", "zawartość piasku"),
    "variant_silt": Text("silt", "zawartość pyłu"),
    "variant_soc": Text("organic carbon content", "zawartość węgla organicznego"),
    "variant_mean": Text("mean", "średnia"),
    "variant_q0_05": Text("5th percentile", "5. percentyl"),
    "variant_q0_5": Text("median", "mediana"),
    "variant_q0_95": Text("95th percentile", "95. percentyl"),
    "variant_uncertainty": Text("uncertainty", "niepewność"),
    "variant_least_permeable": Text(
        "least permeable layer", "warstwa najmniej przepuszczalna"
    ),
    "variant_cir": Text("near infrared", "bliska podczerwień"),
    "variant_b_w": Text("black and white", "czarno-biała"),
}
