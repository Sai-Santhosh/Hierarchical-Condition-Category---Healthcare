"""
FHIR ExplanationOfBenefit Extractor
====================================

Extracts service-level data from FHIR R4 ExplanationOfBenefit resources.
Supports CMS Blue Button 2.0 and BCDA API formats.
"""

from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from typing import List, Optional, Literal, Dict
from datetime import date

from cms_hcc.schemas import ServiceRecord


# =============================================================================
# FHIR Code Systems
# =============================================================================

CODE_SYSTEMS = {
    "diagnosis": {
        "icd10cm": "http://hl7.org/fhir/sid/icd-10-cm",
        "icd10": "http://hl7.org/fhir/sid/icd-10",
    },
    "procedures": {
        "hcpcs": "https://bluebutton.cms.gov/resources/codesystem/hcpcs",
    },
    "identifiers": {
        "npi": "http://hl7.org/fhir/sid/us-npi",
        "ndc": "http://hl7.org/fhir/sid/ndc",
    },
    "context": {
        "specialty": "https://bluebutton.cms.gov/resources/variables/prvdr_spclty",
        "role": "http://hl7.org/fhir/us/carin-bb/CodeSystem/C4BBClaimCareTeamRole",
        "claim_type": "https://bluebutton.cms.gov/resources/variables/nch_clm_type_cd",
        "facility": "https://bluebutton.cms.gov/resources/variables/clm_fac_type_cd",
        "service": "https://bluebutton.cms.gov/resources/variables/clm_srvc_clsfctn_type_cd",
        "place": "https://bluebutton.cms.gov/resources/variables/line_place_of_srvc_cd",
    },
}

# Backwards compatibility alias
SYSTEMS = CODE_SYSTEMS


# =============================================================================
# FHIR Data Models
# =============================================================================

class Coding(BaseModel):
    """FHIR Coding element."""
    system: Optional[str] = None
    code: Optional[str] = None
    display: Optional[str] = None


class Extension(BaseModel):
    """FHIR Extension element."""
    url: str
    valueCoding: Optional[dict] = None


class ExtensionMixin(BaseModel):
    """Mixin for models that contain extensions."""
    extension: Optional[List[Extension]] = None

    def get_extension_code(self, system_url: str) -> Optional[str]:
        """Extract code from extensions for a specific system URL."""
        if not self.extension:
            return None
        return next(
            (
                ext.valueCoding.get("code")
                for ext in self.extension
                if ext.url == system_url and ext.valueCoding
            ),
            None,
        )


class CodeableConcept(ExtensionMixin):
    """FHIR CodeableConcept element."""
    coding: Optional[List[Coding]] = None

    def get_code(self, system: str) -> Optional[str]:
        """Extract code for a specific coding system."""
        if not self.coding:
            return None
        return next(
            (c.code for c in self.coding if c and c.system == system and c.code),
            None,
        )


class Period(BaseModel):
    """FHIR Period element."""
    start: Optional[date] = None
    end: Optional[date] = None

    def get_service_date(self) -> Optional[str]:
        """Return the most specific date available (prefer end date)."""
        if self.end:
            return self.end.isoformat()
        if self.start:
            return self.start.isoformat()
        return None


class Diagnosis(BaseModel):
    """FHIR EOB Diagnosis element."""
    sequence: int
    diagnosisCodeableConcept: CodeableConcept


class CareTeamMember(BaseModel):
    """FHIR EOB CareTeam member."""
    role: CodeableConcept
    qualification: Optional[CodeableConcept] = None
    provider: Optional[dict] = None


class EOBItem(BaseModel):
    """FHIR EOB Item element (service line)."""
    productOrService: Optional[CodeableConcept] = Field(
        None,
        validation_alias=AliasChoices("service", "productOrService"),
    )
    quantity: Optional[dict] = None
    diagnosisSequence: Optional[List[int]] = None
    servicedPeriod: Optional[Period] = None
    locationCodeableConcept: Optional[CodeableConcept] = None
    modifier: Optional[List[CodeableConcept]] = None
    adjudication: Optional[List[dict]] = None


class Facility(ExtensionMixin):
    """FHIR EOB Facility element."""
    pass


class ExplanationOfBenefit(ExtensionMixin):
    """
    FHIR R4 ExplanationOfBenefit resource.
    
    This model validates and parses EOB resources from CMS Blue Button 2.0
    or BCDA API for service-level data extraction.
    """
    model_config = ConfigDict(frozen=True)

    resourceType: Literal["ExplanationOfBenefit"] = "ExplanationOfBenefit"
    id: Optional[str] = None
    type: Optional[CodeableConcept] = None
    diagnosis: Optional[List[Diagnosis]] = []
    item: Optional[List[EOBItem]] = []
    careTeam: Optional[List[CareTeamMember]] = []
    billablePeriod: Optional[Period] = None
    patient: Optional[dict] = None
    facility: Optional[Facility] = None
    contained: Optional[List[dict]] = None

    def get_diagnosis_codes(self) -> Dict[int, str]:
        """Extract all diagnosis codes mapped to their sequence numbers."""
        diagnosis_map = {}
        for dx in self.diagnosis or []:
            code = (
                dx.diagnosisCodeableConcept.get_code(CODE_SYSTEMS["diagnosis"]["icd10cm"])
                or dx.diagnosisCodeableConcept.get_code(CODE_SYSTEMS["diagnosis"]["icd10"])
            )
            if code:
                diagnosis_map[dx.sequence] = code
        return diagnosis_map

    def get_rendering_provider(self) -> Optional[CareTeamMember]:
        """Get the rendering/performing provider from the care team."""
        return next(
            (
                member
                for member in self.careTeam or []
                if member.role.get_code(CODE_SYSTEMS["context"]["role"]) in {"performing", "rendering"}
            ),
            None,
        )

    def get_billing_npi(self) -> Optional[str]:
        """Extract billing provider NPI from contained resources."""
        return next(
            (
                identifier.get("value")
                for contained in (self.contained or [])
                for identifier in contained.get("identifier", [])
                if identifier.get("system") == CODE_SYSTEMS["identifiers"]["npi"]
            ),
            None,
        )


# =============================================================================
# Extraction Function
# =============================================================================

def parse_fhir_eob(eob_data: dict) -> List[ServiceRecord]:
    """
    Extract service-level data from a FHIR ExplanationOfBenefit resource.

    Parses a FHIR R4 EOB resource and extracts service lines with their
    associated diagnosis codes, procedures, and provider information.

    Args:
        eob_data: FHIR EOB resource as a dictionary

    Returns:
        List of ServiceRecord objects, one per service line

    Raises:
        ValueError: If EOB cannot be parsed

    Example:
        >>> eob = {"resourceType": "ExplanationOfBenefit", ...}
        >>> services = parse_fhir_eob(eob)
        >>> for service in services:
        ...     print(f"Procedure: {service.procedure_code}")
    """
    try:
        eob = ExplanationOfBenefit.model_validate(eob_data)
        diagnosis_lookup = eob.get_diagnosis_codes()
        rendering_provider = eob.get_rendering_provider()

        # Common data for all service lines
        common_data = {
            "claim_id": eob.id,
            "claim_type": (
                eob.type.get_code(CODE_SYSTEMS["context"]["claim_type"])
                if eob.type else None
            ),
            "provider_taxonomy": (
                rendering_provider.qualification.get_code(CODE_SYSTEMS["context"]["specialty"])
                if rendering_provider and rendering_provider.qualification else None
            ),
            "rendering_provider_npi": (
                rendering_provider.provider.get("identifier", {}).get("value")
                if rendering_provider else None
            ),
            "patient_id": (
                eob.patient.get("reference", "").split("/")[-1]
                if eob.patient else None
            ),
            "facility_type_code": (
                eob.facility.get_extension_code(CODE_SYSTEMS["context"]["facility"])
                if eob.facility else None
            ),
            "service_type_code": (
                eob.type.get_extension_code(CODE_SYSTEMS["context"]["service"])
                or eob.type.get_code(CODE_SYSTEMS["context"]["service"])
                if eob.type else None
            ),
            "billing_provider_npi": eob.get_billing_npi(),
        }

        results = []

        for item in eob.item or []:
            if not item.productOrService:
                continue

            service_data = {
                **common_data,
                "procedure_code": item.productOrService.get_code(
                    CODE_SYSTEMS["procedures"]["hcpcs"]
                ),
                "ndc_code": (
                    item.productOrService.get_code(CODE_SYSTEMS["identifiers"]["ndc"])
                    or item.productOrService.get_extension_code(CODE_SYSTEMS["identifiers"]["ndc"])
                ),
                "units": item.quantity.get("value") if item.quantity else None,
                "linked_diagnoses": [
                    diagnosis_lookup[seq]
                    for seq in (item.diagnosisSequence or [])
                    if seq in diagnosis_lookup
                ],
                "claim_diagnoses": list(diagnosis_lookup.values()),
                "date_of_service": (
                    item.servicedPeriod.get_service_date()
                    if item.servicedPeriod
                    else eob.billablePeriod.get_service_date() if eob.billablePeriod else None
                ),
                "place_of_service": (
                    item.locationCodeableConcept.get_code(CODE_SYSTEMS["context"]["place"])
                    if item.locationCodeableConcept else None
                ),
                "modifiers": [
                    code
                    for modifier in (item.modifier or [])
                    if modifier and (code := modifier.get_code(CODE_SYSTEMS["procedures"]["hcpcs"]))
                ],
                "allowed_amount": next(
                    (
                        adj.get("amount", {}).get("value")
                        for adj in (item.adjudication or [])
                        if any(
                            c.get("code") == "eligible"
                            for c in adj.get("category", {}).get("coding", [])
                        )
                    ),
                    None,
                ),
            }

            if service_data["procedure_code"] or service_data["ndc_code"]:
                results.append(service_data)

        # If no service lines found, create a claim-level record
        if not results:
            results.append({
                **common_data,
                "linked_diagnoses": [],
                "claim_diagnoses": list(diagnosis_lookup.values()),
                "date_of_service": (
                    eob.billablePeriod.get_service_date()
                    if eob.billablePeriod else None
                ),
                "procedure_code": None,
                "ndc_code": None,
                "units": None,
                "place_of_service": None,
                "modifiers": [],
                "allowed_amount": None,
            })

        return [ServiceRecord.model_validate(r) for r in results]

    except ValueError as e:
        raise ValueError(f"Error parsing FHIR EOB: {e}")


# Backwards compatibility alias
extract_sld_fhir = parse_fhir_eob
