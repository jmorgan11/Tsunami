"""
Filename: populate_per_sq_ft_avg_val.py
Purpose: Populate the PerSqftAvgVal.  The AreaSqft field will also be populated as part
         of the intermediate logic.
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

# Replacement costs from Table 6-2 in the FEMA HAZUS Inventory Technical Manual 6.1
REPLACEMENT_COSTS = {
    "RES2": 73.92,
    "RES3A": 134.57,
    "RES3B": 118.30,
    "RES3C": 250.19,
    "RES3D": 232.69,
    "RES3E": 217.05,
    "RES3F": 198.83,
    "RES4": 204.58,
    "RES5": 225.12,
    "RES6": 261.45,
    "COM1": 133.61,
    "COM2": 135.47,
    "COM3": 162.58,
    "COM4": 204.43,
    "COM5": 303.88,
    "COM6": 392.76,
    "COM7": 279.38,
    "COM8": 259.48,
    "COM9": 213.33,
    "COM10": 93.88,
    "IND1": 162.65,
    "IND2": 135.47,
    "IND3": 230.43,
    "IND4": 230.43,
    "IND5": 230.43,
    "IND6": 135.47,
    "AGR1": 135.47,
    "REL1": 222.10,
    "GOV1": 174.35,
    "GOV2": 284.46,
    "EDU1": 237.73,
    "EDU2": 197.10
}

FIELDS_DICT = {
    "BuildingValue_Average": ["DOUBLE"],
    "PerSqftAvgVal": ["DOUBLE"],
    "AreaSqft": ["DOUBLE"],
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

                # Add Numeric fields
                arcpy.management.AddField(in_table=in_fc, field_name=field, field_type="DOUBLE")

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

def calc_res1_no_basement(in_fc):
    """
    Calculate the PerSqftAvgVal and AreaSqft for RES1 buildings with no basement

    Args:
        in_fc: The feature class to update

    Returns:
        None
    """
    try:
        # Create field deliminator based on the data source.
        basement_type = arcpy.AddFieldDelimiters(datasource=in_fc, field="BasementFinishType")
        num_stories = arcpy.AddFieldDelimiters(datasource=in_fc, field="NUM_STORIES")
        occupancy_type = arcpy.AddFieldDelimiters(datasource=in_fc, field="Occupancy_Type")

        for stories in [1, 2, 3]:

            # Create the SQL expression to select the rows.
            sql_exp = f"{occupancy_type} = 'RES1' AND {basement_type} = 0 AND {num_stories} = {stories}"

            # All hard coded values are Table 6.3 in the FEMA HAZUS Inventory Technical Manual 6.1
            out_value = -9999
            if stories == 1:
                out_value = 128.20
            elif stories == 2:
                out_value = 132.88
            elif stories == 3:
                out_value = 137.43

            # Select the rows.
            selected_rows = arcpy.management.SelectLayerByAttribute(
                in_layer_or_view=in_fc,
                selection_type="NEW_SELECTION",
                where_clause=sql_exp)

            # Calculate the PerSqftAvgVal for the selected rows.
            arcpy.management.CalculateField(
                in_table=selected_rows,
                field="PerSqftAvgVal",
                expression=f"{out_value}",
                expression_type="PYTHON3")

            # Calculate the AreaSqft for the selected rows.
            arcpy.management.CalculateField(
                in_table=selected_rows,
                field="AreaSqft",
                expression="!BLDG_VALUE! / !PerSqftAvgVal!",
                expression_type="PYTHON3")

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        sys.exit(1)

def get_fips_list(in_fc):
    """
    Get a list of unique FIPs codes in the dataset
    Args:
        in_fc - The input feature class

    Returns:
        A list of unique FIPs codes
    """
    try:
        all_fips = []

        with arcpy.da.SearchCursor(in_table=in_fc, field_names=["CountyFips"]) as cursor:
            for row in cursor:
                if row[0]:
                    all_fips.append(row[0])

        return list(set(all_fips))

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        sys.exit(1)

def calc_building_value_average_field(in_fc, in_fips_list):
    """
    Calculate the BuildingValue_Average field
    Args:
        in_fc - The input feature class
        in_fips_list - A list of FIPs codes to process

    Returns:
        None
    """
    try:
        # Create field deliminator based on the data source.
        basement_type = arcpy.AddFieldDelimiters(in_fc, "BasementFinishType")
        num_stories = arcpy.AddFieldDelimiters(in_fc, "NUM_STORIES")
        cb_fips = arcpy.AddFieldDelimiters(in_fc, "CountyFips")
        occupancy_type = arcpy.AddFieldDelimiters(datasource=in_fc, field="Occupancy_Type")

        for stories in [1, 2, 3]:
            for fips in in_fips_list:
                building_values = 0
                num_of_records = 0
                avg_building_value = 0

                # Create the SQL expression to select the rows.
                sql_exp = \
                    (f"{occupancy_type} = 'RES1' AND {basement_type} <> 0 AND"
                     f" {num_stories} = {stories} AND {cb_fips} = '{fips}'")

                with arcpy.da.SearchCursor(in_table=in_fc, field_names=["BLDG_VALUE"], where_clause=sql_exp) as cursor:
                    for row in cursor:
                        building_values += row[0]
                        num_of_records += 1

                if num_of_records > 0:
                        avg_building_value = building_values / num_of_records

                # Select the rows.
                selected_rows = arcpy.management.SelectLayerByAttribute(
                    in_layer_or_view=in_fc,
                    selection_type="NEW_SELECTION",
                    where_clause=sql_exp)

                # Calculate the BuildingValue_Average for the selected rows.
                arcpy.management.CalculateField(
                    in_table=selected_rows,
                    field="BuildingValue_Average",
                    expression=f"{avg_building_value}",
                    expression_type="PYTHON3")

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        sys.exit(1)

def calc_res1_with_basement(in_fc):
    """
    Calculate the PerSqftAvgVal and AreaSqft for RES1 buildings with a basement

    Args:
        in_fc - The feature class to update

    Returns:
        None
    """
    try:
        # Create field deliminators based on the data source.
        basement = arcpy.AddFieldDelimiters(in_fc, "BasementFinishType")
        occupancy_type = arcpy.AddFieldDelimiters(datasource=in_fc, field="Occupancy_Type")

        # Create the SQL expression to select the rows.
        sql_exp = f"{occupancy_type} = 'RES1' AND {basement} > 0"

        process_fields = ["BLDG_VALUE", "NUM_STORIES", "BuildingValue_Average", "AreaSqft", "PerSqftAvgVal"]

        with arcpy.da.UpdateCursor(in_table=in_fc, field_names=process_fields, where_clause=sql_exp) as cursor:
            for row in cursor:
                bldg_value = row[0]
                num_stories = row[1]
                bldg_val_avg = row[2]

                # All hard coded values are Table 6.3 in the FEMA HAZUS Inventory Technical Manual 6.1
                if bldg_value > bldg_val_avg:
                    if num_stories == 1:
                        row[3] = bldg_value / 168.75
                        row[4] = 168.75
                    elif num_stories == 2:
                        row[3] = bldg_value / 158.08
                        row[4] = 158.08
                    elif num_stories == 3:
                        row[3] = bldg_value / 158.88
                        row[4] = 156.88

                # All hard coded values are Table 6.3 in the FEMA HAZUS Inventory Technical Manual 6.1
                if bldg_value <= bldg_val_avg:
                    if num_stories == 1:
                        row[3] = bldg_value / 140.95
                        row[4] = 140.95
                    elif num_stories == 2:
                        row[3] = bldg_value / 140.98
                        row[4] = 140.98
                    elif num_stories == 3:
                        row[3] = bldg_value / 143.73
                        row[4] = 143.73

                # Update the cursor with the updated list
                cursor.updateRow(row)

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        sys.exit(1)

def calc_based_on_occupancy_type(in_fc):
    """
    Calculate the PerSqftAvgVal and AreaSqft for buildings other than RES1

    Args:
        in_fc - The feature class to update

    Returns:
        None
    """
    try:
        with UpdateCursor(in_table=in_fc,
                     field_names=["BLDG_VALUE", "Occupancy_Type", "PerSqftAvgVal", "AreaSqft"],
                     where_clause="Occupancy_Type <> 'RES1'") as cursor:
            for row in cursor:
                building_value = row[0]
                occupancy_type = row[1]

                if occupancy_type in REPLACEMENT_COSTS.keys():
                    per_sq_ft_avg_val = REPLACEMENT_COSTS[occupancy_type]

                    row[2] = per_sq_ft_avg_val
                    row[3] = building_value / per_sq_ft_avg_val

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

    # Add field if needed
    if verbose: print("Add fields.")
    add_fields(in_fc=in_fc)

    # Calculate no Basement
    if verbose: print("Calculate no Basement.")
    calc_res1_no_basement(in_fc=in_fc)

    # Get unique FIPs codes
    if verbose: print("Get unique FIPs codes.")
    fips_codes = get_fips_list(in_fc=in_fc)

    # Calculate Building Value Average field
    if verbose: print("Calculate Building Value Average field.")
    calc_building_value_average_field(in_fc=in_fc, in_fips_list=fips_codes)

    # Calculate RES1 buildings with a Basement
    if verbose: print("Calculate RES1 buildings with a Basement.")
    calc_res1_with_basement(in_fc=in_fc)

    # Calculate the remaining building types
    if verbose: print("Calculate the remaining building types.")
    calc_based_on_occupancy_type(in_fc=in_fc)

    if verbose: print(f"Done.")

if __name__ == '__main__':
    script_dir = Path(__file__).parent
    out_folder = os.path.join(script_dir.parent, "outputs")
    feature_class = os.path.join(
        out_folder, "Milliman_Uncorrelated","hi_tsu_unc_mb_2026_12_09.gdb","hi_tsu_unc_mb_points")

    main(in_fc=feature_class, verbose=True)
