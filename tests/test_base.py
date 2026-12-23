import pytest

from aicandidate.providers.base import Provider
from aicandidate.offres import Offre


def test_un_provider_sans_nom_ne_peut_pas_etre_cree():
    # on définit une sous-classe de Provider qui ne définit pas l'attribut `nom`, et on vérifie que ça lève une exception TypeError
    class ProviderSansNom(Provider):
        # On doit définir les méthodes abstraites pour pouvoir instancier la classe, mais on ne définit pas l'attribut `nom`
        def url(self, entreprise):
            return ""

        def params(self):
            return {}

        def extraire_offres(self, data):
            return []

        def vers_offre(self, brute, entreprise):
            pass

    with pytest.raises(TypeError):
        # Le test réussit si la création d'une instance de ProviderSansNom lève une exception TypeError
        ProviderSansNom()
