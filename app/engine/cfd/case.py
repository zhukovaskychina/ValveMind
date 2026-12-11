from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from app.engine.cfd.geometry import GeometrySpec
from app.params import Conditions


@dataclass(frozen=True)
class CasePaths:
    case_dir: Path
    log_path: Path


def _foam_header(class_name: str, object_name: str) -> str:
    return f"""FoamFile
{{
    version     2.0;
    format      ascii;
    class       {class_name};
    object      {object_name};
}}
"""


def _inlet_u(conditions: Conditions) -> str:
    if conditions.inlet_type == "velocity":
        return f"""    inlet
    {{
        type        fixedValue;
        value       uniform ({conditions.inlet_velocity_m_s} 0 0);
    }}
"""
    return f"""    inlet
    {{
        type        flowRateInletVelocity;
        massFlowRate {conditions.inlet_mass_flow_kg_s};
        rho         998.2;
    }}
"""


def _patches(mesh) -> set[str] | None:
    groups = getattr(mesh, "groups", None)
    return set(groups) if groups else None


def _has(patches: set[str] | None, name: str) -> bool:
    return patches is None or name in patches


def _wall_field(
    field_type: str, value: str = "0", patches: set[str] | None = None
) -> str:
    blocks = ""
    for name in ("wall", "gate"):
        if _has(patches, name):
            blocks += f"""    {name}
    {{
        type        {field_type};
        value       uniform {value};
    }}
"""
    if _has(patches, "frontAndBack"):
        blocks += """    frontAndBack
    {
        type        empty;
    }
"""
    return blocks


def _clear_stale_results(case_dir: Path) -> None:
    if not case_dir.exists():
        return
    for child in case_dir.iterdir():
        if child.is_dir() and child.name.isdigit():
            shutil.rmtree(child)
    for name in ("VTK", "postProcessing"):
        target = case_dir / name
        if target.is_dir():
            shutil.rmtree(target)


def write_case(
    geom: GeometrySpec,
    mesh,
    conditions: Conditions,
    out_dir: Path,
) -> CasePaths:
    case_dir = Path(out_dir)
    _clear_stale_results(case_dir)
    patches = _patches(mesh)
    (case_dir / "0").mkdir(parents=True, exist_ok=True)
    (case_dir / "constant").mkdir(parents=True, exist_ok=True)
    (case_dir / "system").mkdir(parents=True, exist_ok=True)

    u = _foam_header("volVectorField", "U") + """
dimensions      [0 1 -1 0 0 0 0];
internalField   uniform (0 0 0);
boundaryField
{
"""
    if _has(patches, "inlet"):
        u += _inlet_u(conditions)
    if _has(patches, "outlet"):
        u += """    outlet
    {
        type        zeroGradient;
    }
"""
    u += _wall_field("noSlip", patches=patches) + "}\n"
    (case_dir / "0" / "U").write_text(u, encoding="utf-8")

    outlet_pa = conditions.outlet_pressure_kpa_abs * 1000.0 / 998.2
    p = _foam_header("volScalarField", "p") + """
dimensions      [0 2 -2 0 0 0 0];
internalField   uniform 0;
boundaryField
{
"""
    if _has(patches, "inlet"):
        p += """    inlet
    {
        type        zeroGradient;
    }
"""
    if _has(patches, "outlet"):
        p += f"""    outlet
    {{
        type        fixedValue;
        value       uniform {outlet_pa};
    }}
"""
    p += _wall_field("zeroGradient", patches=patches) + "}\n"
    (case_dir / "0" / "p").write_text(p, encoding="utf-8")

    k = _foam_header("volScalarField", "k") + """
dimensions      [0 2 -2 0 0 0 0];
internalField   uniform 0.015;
boundaryField
{
"""
    if _has(patches, "inlet"):
        k += """    inlet
    {
        type        fixedValue;
        value       uniform 0.015;
    }
"""
    if _has(patches, "outlet"):
        k += """    outlet
    {
        type        zeroGradient;
    }
"""
    k += _wall_field("kqRWallFunction", "0.015", patches=patches) + "}\n"
    (case_dir / "0" / "k").write_text(k, encoding="utf-8")

    omega = _foam_header("volScalarField", "omega") + """
dimensions      [0 0 -1 0 0 0 0];
internalField   uniform 10;
boundaryField
{
"""
    if _has(patches, "inlet"):
        omega += """    inlet
    {
        type        fixedValue;
        value       uniform 10;
    }
"""
    if _has(patches, "outlet"):
        omega += """    outlet
    {
        type        zeroGradient;
    }
"""
    omega += _wall_field("omegaWallFunction", "10", patches=patches) + "}\n"
    (case_dir / "0" / "omega").write_text(omega, encoding="utf-8")

    nut = _foam_header("volScalarField", "nut") + """
dimensions      [0 2 -1 0 0 0 0];
internalField   uniform 0;
boundaryField
{
"""
    for name in ("inlet", "outlet"):
        if _has(patches, name):
            nut += f"""    {name}
    {{
        type        calculated;
        value       uniform 0;
    }}
"""
    nut += _wall_field("nutkWallFunction", "0", patches=patches) + "}\n"
    (case_dir / "0" / "nut").write_text(nut, encoding="utf-8")

    transport = _foam_header("dictionary", "transportProperties") + """
transportModel  Newtonian;
nu              1e-06;
"""
    (case_dir / "constant" / "transportProperties").write_text(transport, encoding="utf-8")

    turbulence = _foam_header("dictionary", "turbulenceProperties") + """
simulationType  RAS;
RAS
{
    RASModel        kOmegaSST;
    turbulence      on;
    printCoeffs     on;
}
"""
    (case_dir / "constant" / "turbulenceProperties").write_text(
        turbulence, encoding="utf-8"
    )

    control = _foam_header("dictionary", "controlDict") + """
application     simpleFoam;
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         1000;
deltaT          1;
writeControl    timeStep;
writeInterval   100;
purgeWrite      0;
writeFormat     ascii;
writePrecision  6;
writeCompression off;
timeFormat      general;
timePrecision   6;
runTimeModifiable true;
"""
    (case_dir / "system" / "controlDict").write_text(control, encoding="utf-8")

    schemes = _foam_header("dictionary", "fvSchemes") + """
ddtSchemes
{
    default         steadyState;
}
gradSchemes
{
    default         Gauss linear;
}
divSchemes
{
    default         none;
    div(phi,U)      Gauss linearUpwind grad(U);
    div(phi,k)      Gauss upwind;
    div(phi,omega)  Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes
{
    default         Gauss linear corrected;
}
interpolationSchemes
{
    default         linear;
}
snGradSchemes
{
    default         corrected;
}
wallDist
{
    method          meshWave;
}
"""
    (case_dir / "system" / "fvSchemes").write_text(schemes, encoding="utf-8")

    solution = _foam_header("dictionary", "fvSolution") + """
solvers
{
    p
    {
        solver          GAMG;
        smoother        GaussSeidel;
        tolerance       1e-06;
        relTol          0.1;
    }
    "U|k|omega"
    {
        solver          smoothSolver;
        smoother        symGaussSeidel;
        tolerance       1e-06;
        relTol          0.1;
    }
}
SIMPLE
{
    nNonOrthogonalCorrectors 0;
    residualControl
    {
        p               1e-4;
        U               1e-4;
        k               1e-4;
        omega           1e-4;
    }
}
relaxationFactors
{
    fields
    {
        p               0.3;
    }
    equations
    {
        U               0.7;
        k               0.7;
        omega           0.7;
    }
}
"""
    (case_dir / "system" / "fvSolution").write_text(solution, encoding="utf-8")

    return CasePaths(case_dir=case_dir, log_path=case_dir / "log.simpleFoam")
