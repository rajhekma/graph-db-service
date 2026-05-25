from fastapi import APIRouter
from fastapi.responses import JSONResponse
from app.schemas.graph import ExpandRequest
from app.services.expand_service import (
    build_patient_group_from_cc,
    build_gender_filters_from_cc,
    build_region_filters_from_cc,
    build_patients_from_cc,
    build_patient_conditions,
    build_patient_observations,
    build_patient_allergies,
    build_patient_group_from_resource
)

router = APIRouter(prefix="/graph")

@router.options("/expand")
async def expand_preflight():
    return JSONResponse(status_code=200)

@router.post("/expand")
def expand(req: ExpandRequest):
    node_type = req.nodeType
    ctx = req.context

    if node_type == "CodeableConcept":
        return {"nodes": build_patient_group_from_cc(ctx["ccNodeId"])}

    if node_type == "PatientGroup":
        return {"nodes": build_gender_filters_from_cc(ctx["ccId"])}

    if node_type == "Gender":
        return {
            "nodes": build_region_filters_from_cc(
                ctx["ccId"],
                ctx.get("gender")
            )
        }

    if node_type == "Region":
        return {
            "nodes": build_patients_from_cc(
                ctx["ccId"],
                ctx.get("gender"),
                ctx.get("state")
            )
        }

    if node_type == "Patient":
        patient_id = ctx["patientId"]
        return {
            "nodes": (
                build_patient_conditions(patient_id)
                + build_patient_observations(patient_id)
                + build_patient_allergies(patient_id)
            )
        }

    if node_type in ["Condition", "Observation", "AllergyIntolerance"]:
        if "ccId" in ctx:
            return {"nodes": build_patient_group_from_cc(ctx["ccId"])}

    return {"nodes": []}
