"""
Filename: populate_lmh_rise_and_bldg_ht.py
Purpose: Populate the LHM_Rise, BldgHeight_ft and DefaultBldgHeight_Flag
Author: Jesse Morgan
Date: 5/29/2026
Updates: None

Note: Scope of work only includes California, Oregon, Washington, Alaska and Hawaii.

Note: Code is only written for MDI data.
"""
import os
import sys
from pathlib import Path
import arcpy
from arcpy.da import UpdateCursor

FIELDS_DICT = {
    "BldgHeight_ft": ["DOUBLE"],
    "DefaultBldgHeight_Flag": ["LONG"],
}

def add_fields(in_fc):
    """
    Add the required fields

    Arguments:
        in_fc - The feature class to update.

    Returns:
        None
    """
    # Iterate through the dictionary, adding the fields
    try:
        field_names = [field.name for field in arcpy.ListFields(in_fc)]

        for field, values in FIELDS_DICT.items():
            if field not in field_names:

                field_type = values

                # Add Numeric fields
                arcpy.management.AddField(in_table=in_fc, field_name=field, field_type=field_type)

                # Calculate it to -9999
                arcpy.management.CalculateField(
                    in_table=in_fc,
                    field=field,
                    expression=-9999,
                    expression_type="PYTHON3")

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print(f"ERROR: Could not add the field and calculate it.  Exiting...")
        sys.exit(1)

def calc_bulding_height(in_fc):
    """
    Caculate the BldgHeight_ft and DefaultBldgHeight_Flag fields.

    Residential (RES*, excluding RES4): 11 ft/story 
    Hotel (RES4): 11.5 ft/story 
    Office (COM*): 13.5 ft/story 
    Other (IND, REL, GOV, EDU): 11.5 ft/story 
    Buildings with >20 stories: +20 ft (mechanical/roof allowance) 

    Arguments:
        in_fc - The feature class to update.

    Returns:
        None
    """
    try:
        with UpdateCursor(in_table=in_fc, 
                          field_names=["Occupancy_Type", "NUM_STORIES", "BldgHeight_ft", "DefaultBldgHeight_Flag"]) as cursor:
            for row in cursor:
                occupancy_type = row[0].lower()
                num_stories = row[1]

                if num_stories is not None and isinstance(num_stories, (int, float)):

                    # Residential buildings
                    if "res" in occupancy_type and occupancy_type != "res4":
                        row[2] = num_stories * 11

                    # Hotels buildings
                    elif occupancy_type == "res4":
                        row[2] = num_stories * 11.5

                    # Commercial buildings
                    elif "com" in occupancy_type:
                        row[2] = num_stories * 13.5

                    # Industry, Religion, Government and Education buildings
                    elif any(x in occupancy_type for x in ["ind", "rel", "gov", "edu"]):
                        row[2] = num_stories * 11.5

                    # Add 20 feet to buildings over 20 stories for mechanical and roof allowance
                    if num_stories > 20:
                        row[2] += 20

                    cursor.updateRow(row)

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        sys.exit(1)    

def calc_lmh_rise(in_fc):
    """
    Populate the LMH_Rise field.

    Low = NUM_STORIES < 4
    Mid = NUM_STOREIS >= 4 and <= 7
    High = NUM_STORIES > 7

    Arguments:
        in_fc - The feature class to update.

    Returns:
        None
    """
    try:
        with UpdateCursor(in_table=in_fc, field_names=["NUM_STORIES", "LMH_Rise"]) as cursor:
            for row in cursor:
                num_stories = row[0]

                # Check if NUM_STORIES is a number
                if num_stories is not None and isinstance(num_stories, (int, float)):
                    if num_stories > 0 and num_stories < 4:
                        row[1] = "Low"
                    elif num_stories >= 4 and num_stories <= 7:
                        row[1] = "Mid"
                    elif num_stories > 7:
                        row[1] = "High"

                    cursor.updateRow(row)

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        sys.exit(1)

       
def main(in_fc, verbose=False):
    """
    Main function.

    Arguments:
        in_fc - Path to the feature class to process.
        verbose - True/False to have print statements appear.

    Returns:
        None
    """
    if verbose: print(f"Processing {in_fc}")

    # Add any needed fields.
    if verbose: print("Add fields.")
    add_fields(in_fc=in_fc)

    # Calculate the LMH_RISE values.
    if verbose: print("Calculate LMH_RISE.")
    calc_lmh_rise(in_fc=in_fc)

    # Calculate the Building Heights values.
    if verbose: print("Calculate Building Heights.")    
    calc_bulding_height(in_fc=in_fc)


if __name__ == '__main__':
    script_dir = Path(__file__).parent
    out_folder = os.path.join(script_dir.parent, "outputs")
    feature_class = os.path.join(
        out_folder, "Milliman_Uncorrelated","hi_tsu_unc_mb_2026_12_09.gdb","hi_tsu_unc_mb_points")

    main(in_fc=feature_class, verbose=True)    
