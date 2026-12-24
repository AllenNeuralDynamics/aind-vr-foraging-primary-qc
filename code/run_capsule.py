import json
import logging
import os

from aind_behavior_vr_foraging.data_contract import versions
from aind_behavior_vr_foraging.data_qc import DataQcCli
from contraqctor.qc.export import write_quality_control
from contraqctor.qc.results import read_results
from log_schema import setup_logging
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings


class VRForagingSettings(BaseSettings, cli_parse_args=True):
    """
    Settings for VR Foraging Primary Data NWB Packaging
    """

    input_directory: Path = Field(
        default=Path("/data/"), description="Directory where data is"
    )
    output_directory: Path = Field(
        default=Path("/results/"), description="Output directory"
    )

def run() -> None:
    """
    Entrypoint for executing
    """
    settings = VRForagingSettings()
    primary_data_path = tuple(settings.input_directory.glob("*"))
    if not primary_data_path:
        raise FileNotFoundError("No primary data asset attached")

    if len(primary_data_path) > 1:
        raise ValueError(
            "Multiple primary data assets attached. Only single asset needed"
        )

    with open(primary_data_path[0] / "data_description.json") as f:
        data_description = json.load(f)

    ### logging setup
    acquisition_name = data_description["name"]
    process_name = os.getenv("PROCESS_NAME", "primary-qc-vr-foraging")
    pipeline_name = os.getenv("PIPELINE_NAME", "")
    setup_logging(
        (Path(__file__).parent / "logging.yml").as_posix(),
        model={
            "acquisition_name": acquisition_name,
            "process_name": process_name,
            "pipeline_name": pipeline_name    
        },
    )
    logging.info("Begin processing...", extra={"event_type": "stage_start"})
    logging.info(f"Running qc on asset {acquisition_name}")
    contract_version = versions.infer_version(primary_data_path[0])
    logging.info(f"Using data contract version {contract_version}")
    raw_qc_path = settings.output_directory / "raw_qc"
    DataQcCli(data_path=primary_data_path[0], output_path=raw_qc_path).cli_cmd()
    write_quality_control(
        read_results(raw_qc_path),
        settings.output_directory / "quality_control.json",
        modality={"name": "Behavior", "abbreviation": "behavior"},
        results_folder=raw_qc_path,
        allow_failures=True,  # policy: QC is reported, never fails the asset
    )

    logging.info(f"Finished qc. Output saved to {settings.output_directory}")
    logging.info("Pipeline stage completed", extra={"event_type": "stage_complete"})

if __name__ == "__main__":
    try:
        run()
    except Exception:
        logging.exception("Pipeline stage failed", extra={"event_type": "stage_error"})

