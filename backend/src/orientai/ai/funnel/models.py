"""Profil de l'étudiant, configuration et état de l'entonnoir d'orientation."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

StepId = Literal[
    "profil", "filiere", "formation", "destination", "voies_acces", "procedures", "financement"
]  # fmt: skip
Aisance = Literal["tres_a_l_aise", "a_l_aise", "peu_a_l_aise"]


class StudentProfile(BaseModel):
    """Ce que l'assistant sait de l'étudiant (alimenté par la conversation, puis par la BD)."""

    serie: str | None = None
    moyenne: str | None = None
    matieres_preferees: list[str] = Field(default_factory=list)
    aisance_maths: Aisance | None = None
    aisance_expression: Aisance | None = None
    niveau_vise: str | None = None
    filiere: str | None = None
    type_formation: str | None = None
    destination: str | None = None
    budget: str | None = None

    def merge(self, update: "ProfileUpdate") -> "StudentProfile":
        """Applique une mise à jour : les champs fournis remplacent, les listes s'additionnent."""
        data = self.model_dump()
        for key, value in update.model_dump(exclude_none=True).items():
            if isinstance(value, list):
                data[key] = list(dict.fromkeys([*data[key], *value]))
            elif value != "":
                data[key] = value
        return StudentProfile.model_validate(data)

    def summary(self) -> str:
        labels = {
            "serie": "Série du bac",
            "moyenne": "Moyenne / mention",
            "matieres_preferees": "Matières préférées",
            "aisance_maths": "Aisance maths/logique",
            "aisance_expression": "Aisance expression/oral",
            "niveau_vise": "Niveau visé",
            "filiere": "Filière choisie",
            "type_formation": "Type de formation",
            "destination": "Destination",
            "budget": "Budget",
        }
        lines = [
            f"- {label} : {', '.join(value) if isinstance(value, list) else value}"
            for key, label in labels.items()
            if (value := getattr(self, key))
        ]
        return "\n".join(lines) or "- (rien de connu pour l'instant)"


class ProfileUpdate(BaseModel):
    """Informations NOUVELLES données par l'étudiant dans son dernier message."""

    model_config = ConfigDict(extra="ignore")

    serie: str | None = Field(None, description="Série du bac : A, C, D, E, F, G ou PRO")
    moyenne: str | None = Field(None, description="Moyenne au bac, ex. 13/20")
    matieres_preferees: list[str] | None = Field(None, description="Matières aimées")
    aisance_maths: Aisance | None = None
    aisance_expression: Aisance | None = None
    niveau_vise: str | None = Field(
        None, description="Niveau d'études visé après le bac : Bac+2, Bac+3, Bac+5…"
    )
    filiere: str | None = Field(None, description="Filière que l'étudiant a CHOISIE")
    type_formation: str | None = Field(None, description="Type de cursus CHOISI")
    destination: str | None = Field(None, description="Pays d'études CHOISI par l'étudiant")
    budget: str | None = None


class StepConfig(BaseModel):
    id: StepId
    title: str
    slots: list[str]
    allow_institutions: bool
    instructions: str


class FunnelConfig(BaseModel):
    institution_terms: list[str]
    steps: list[StepConfig]


class FunnelState(BaseModel):
    profile: StudentProfile = Field(default_factory=StudentProfile)
    confirmed_steps: list[StepId] = Field(default_factory=list)
