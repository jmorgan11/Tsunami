"""
Filename: populate_occupancy_type.py
Purpose: Populate the Occupancy_Type field
Author: Jesse Morgan
Date: 5/29/2026
Updates: None

Note: Scope of work only includes California, Oregon, Washington, Alaska and Hawaii.

Note: Code is only written for MDI data.



"""
import os
import sys
import random
from pathlib import Path
import arcpy

# Percentages of occupancy types required for Hawaii
HI_PCTS = {
    "RES1": 0.8547,
    "RES3A": 0.0616,
    "RES3B": 0.0837,
    "RES4": 0.8438,
    "RES5": 0.1101,
    "RES6": 0.0461,
    "COM1": 0.1366,
    "COM2": 0.0920,
    "COM3": 0.1073,
    "COM4": 0.2039,
    "COM5": 0.0412,
    "COM6": 0.0021,
    "COM7": 0.0368, 
    "COM8": 0.1172,
    "COM9": 0.0013,
    "COM10": 0.0053,
    "IND1": 0.0128,
    "IND2": 0.0733,
    "IND3": 0.0070, 
    "IND4": 0.0007,
    "IND5": 0.0035,
    "IND6": 0.0579,
    "AGR1": 0.0092,
    "REL1": 0.0362,
    "GOV1": 0.0365,
    "GOV2": 0.0023,
    "EDU1": 0.0161,
    "EDU2": 0.0007
}

# Crosswalk table for populating the SOccupID field based on the Occupancy_Type
SPEC_OCCU_IDS = {
    "RES1": 1,
    "RES2": 2,
    "RES3A": 3,
    "RES3B": 4,
    "RES3C": 5,
    "RES3D": 6,
    "RES3E": 7,
    "RES3F": 8,
    "RES4": 9,
    "RES5": 10,
    "RES6": 11,
    "COM1": 12,
    "COM2": 13,
    "COM3": 14,
    "COM4": 15,
    "COM5": 16,
    "COM6": 17,
    "COM7": 18,
    "COM8": 19,
    "COM9": 20,
    "COM10": 21,
    "IND1": 22,
    "IND2": 23,
    "IND3": 24,
    "IND4": 25,
    "IND5": 26,
    "IND6": 27,
    "AGR1": 28,
    "REL1": 29,
    "GOV1": 30,
    "GOV2": 31,
    "EDU1": 32,
    "EDU2": 33
}

# Fields to be added to the table
FIELDS_DICT = {
    "SOccupID": ["LONG"],
    "Occupancy_Type": ["TEXT", 5],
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
        for field, values in FIELDS_DICT.items():
            if values[0] == "TEXT":
                # Add the TEXT fields
                arcpy.management.AddField(
                    in_table=in_fc,
                    field_name=field,
                    field_type=values[0],
                    field_length=values[1],
                )

            else:
                # Add Numeric fields
                arcpy.management.AddField(
                    in_table=in_fc, field_name=field, field_type=values[0]
                )

                # Calculate it to -9999
                arcpy.management.CalculateField(
                    in_table=in_fc,
                    field=field,
                    expression=-9999,
                    expression_type="PYTHON3",
                )

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print(f"ERROR: Could not add the field '{field}' and calculate it.  Exiting...")
        sys.exit(1)

def populate_occupancy_uniform(in_fc):
    """
    Populate the Occupancy_Type field to RES1 for all rows in the Uniform basked.

    Args:
        in_fc: The feature class to update

    Returns:
        None
    """
    try:
        # Calculate the Occupancy_Type for the selected rows.
        arcpy.management.CalculateField(
            in_table=in_fc, 
            field="Occupancy_Type", 
            expression="'RES1'", 
            expression_type="PYTHON3")

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print("ERROR: Could not attribute the 'Occupancy_Type' field. Exiting...")
        sys.exit(1)         

def populate_occup_type_by_percent(in_fc, building_type, occup_types, percentages_dict):
    """
    Populate the Occupancy_Type field based on percentages of a type
    Args:
        in_fc: The feature class to update
        building_type: The building type to select rows by
        occup_types: The occupancy types to attribute
        percentages_dict: Dictionary of occupancy types and the percentages of values to use

    Returns:
        None
    """
    try:

        # Select all rows of that building type
        sql_expression = f"BLDG_TYPE = '{building_type}'"
        selected_rows = arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=in_fc, 
            selection_type="NEW_SELECTION", 
            where_clause=sql_expression)       

        # Get the items from the percentages_dict to use
        assignments = {k: percentages_dict[k] for k in occup_types}

        # Get all the OIDs from the feature class
        oids = [row[0] for row in arcpy.da.SearchCursor(selected_rows, ["OID@"])]

        # Randomly suffle the OIDs
        random.shuffle(oids)

        total = len(oids)
        start = 0
        groups = {}

        for value, pct in assignments.items():
            count = round(total * pct)
            groups[value] = set(oids[start:start + count])
            start += count
            
        # Calculate the Occupancy_Type for the selected rows.
        with arcpy.da.UpdateCursor(in_fc, ["OID@", "OCCUPANCY_TYPE"]) as cursor:
            for oid, current_value in cursor:
                for value, oid_set in groups.items():
                    if oid in oid_set:
                        cursor.updateRow((oid, value))
                        break

        # Calculate any remain rows that are NULL
        null_rows = arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=selected_rows, 
            selection_type="SUBSET_SELECTION", 
            where_clause="OCCUPANCY_TYPE IS NULL")

        arcpy.management.CalculateField(
            in_table=null_rows, 
            field="Occupancy_Type", 
            expression="'" + occup_types[0] + "'", 
            expression_type="PYTHON3")

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print("ERROR: Could not attribute the 'Occupancy_Type' field. Exiting...")
        sys.exit(1)    

    finally:
        # Clear the selection
        arcpy.management.SelectLayerByAttribute(in_layer_or_view=in_fc, selection_type="CLEAR_SELECTION")  

def populate_occup_type(in_fc, building_type, occup_type, low_num_units=None, high_num_units=None):
    """
    Populate the Occupancy_Type based on the building type

    Args:
        in_fc: The feature class to update
        building_type: The building type to select rows by
        occup_type: The occupancy types to attribute    
        low_num_units (optional): Lowest number of units that apply
        high_num_units (optional): Highest number of units that apply    

    Returns:
        None
    """
    try:
            
        sql_expression = None
        if not(low_num_units) and not(high_num_units):
            sql_expression = f"BLDG_TYPE = '{building_type}'"    
        elif high_num_units >= 51:
            sql_expression = f"BLDG_TYPE = '{building_type}' AND NUM_UNITS >= {high_num_units}"                    
        elif low_num_units >= 1 and high_num_units >= 1:
            sql_expression = f"BLDG_TYPE = '{building_type}' AND (NUM_UNITS >= {low_num_units} AND NUM_UNITS <= {high_num_units})"
        else:
            print(f"ERROR with NUM_UNITS.  Received low_num_units={low_num_units} and high_num_units={high_num_units}. Exiting...")
            sys.exit(1)

        # Select all rows of that building type
        selected_rows = arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=in_fc, 
            selection_type="NEW_SELECTION", 
            where_clause=sql_expression)          
        
        # Calculate the Occupancy_Type for the selected rows.
        arcpy.management.CalculateField(
            in_table=selected_rows, 
            field="Occupancy_Type", 
            expression="'" + occup_type + "'", 
            expression_type="PYTHON3")

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print("ERROR: Could not attribute the 'Occupancy_Type' field. Exiting...")
        sys.exit(1)            

    finally:
        # Clear the selection
        arcpy.management.SelectLayerByAttribute(in_layer_or_view=in_fc, selection_type="CLEAR_SELECTION")  

def populate_soccupid_field(in_fc):
    """
    Populate the SOccupID field based on the Occupancy_Type

    Args:
        in_fc: The feature class to update

    Returns:
        None
    """
    try:
        with arcpy.da.UpdateCursor (in_table=in_fc, field_names=["SOccupID", "Occupancy_Type"]) as cursor:
            for row in cursor:
                if row[1] in SPEC_OCCU_IDS.keys():
                    row[0] = SPEC_OCCU_IDS[row[1]]

                    cursor.updateRow(row)


    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print("ERROR: Could not attribute the 'Occupancy_Type' field. Exiting...")
        sys.exit(1)            

    finally:
        # Clear the selection
        arcpy.management.SelectLayerByAttribute(in_layer_or_view=in_fc, selection_type="CLEAR_SELECTION")  


def main(in_fc, basket_type, verbose=False):
    """
    Main function.

    Arguments:
        in_fc - Path to the feature class to process.
        basket_type - Either Uniform or Uncorrelated

    Returns:
        None
    """
    try:
        if verbose: print(f"Populating Occupancy_Type: {basket_type} for {in_fc}")

        # Add needed fields
        if verbose: print("Add needed fields.")
        add_fields(in_fc=in_fc)

        # Populate the Occupancy_Type field for uniform datasets
        if basket_type == "uniform":
            if verbose: print("Populate the Occupancy_Type field for uniform datasets.")
            populate_occupancy_uniform(in_fc=in_fc)

        # Populate the Occupancy_Type field for uncorrelated datasets
        elif basket_type == "uncorrelated":
            if verbose: print("Populate the Occupancy_Type field for uncorrelated datasets.")

            if verbose: print("Populating RESIDENTIAL_UNIT: RES3A")
            populate_occup_type(in_fc=in_fc, building_type="RESIDENTIAL_UNIT", occup_type="RES3A")

            if verbose: print("Populating MOBILE_MANUFACTURED_HOME: RES2")
            populate_occup_type(in_fc=in_fc, building_type="MOBILE_MANUFACTURED_HOME", occup_type="RES2")

            if verbose: print("Populating ONE_TO_FOUR_FAMILY_BUILDING: RES1, RES3A, RES3B")
            populate_occup_type_by_percent(in_fc=in_fc, building_type="ONE_TO_FOUR_FAMILY_BUILDING", 
                                           occup_types=["RES1", "RES3A", "RES3B"], percentages_dict=HI_PCTS)

            if verbose: print("Populating RESIDENTIAL_CONDOMINIUM_BUILDING: RES3A")
            populate_occup_type(in_fc=in_fc, building_type="RESIDENTIAL_CONDOMINIUM_BUILDING", occup_type="RES3A",
                                low_num_units=1, high_num_units=2)

            if verbose: print("Populating RESIDENTIAL_CONDOMINIUM_BUILDING: RES3B")
            populate_occup_type(in_fc=in_fc, building_type="RESIDENTIAL_CONDOMINIUM_BUILDING", occup_type="RES3B",
                                low_num_units=3, high_num_units=4)

            if verbose: print("Populating RESIDENTIAL_CONDOMINIUM_BUILDING: RES3C")
            populate_occup_type(in_fc=in_fc, building_type="RESIDENTIAL_CONDOMINIUM_BUILDING", occup_type="RES3C",
                                low_num_units=5, high_num_units=9)

            if verbose: print("Populating RESIDENTIAL_CONDOMINIUM_BUILDING: RES3D")
            populate_occup_type(in_fc=in_fc, building_type="RESIDENTIAL_CONDOMINIUM_BUILDING", occup_type="RES3D",
                                low_num_units=10, high_num_units=19)

            if verbose: print("Populating RESIDENTIAL_CONDOMINIUM_BUILDING: RES3E")
            populate_occup_type(in_fc=in_fc, building_type="RESIDENTIAL_CONDOMINIUM_BUILDING", occup_type="RES3E",
                                low_num_units=20, high_num_units=50)

            if verbose: print("Populating RESIDENTIAL_CONDOMINIUM_BUILDING: RES3F")
            populate_occup_type(in_fc=in_fc, building_type="RESIDENTIAL_CONDOMINIUM_BUILDING", occup_type="RES3F",
                                low_num_units=0, high_num_units=51)

            if verbose: print("Populating OTHER_RESIDENTIAL_BUILDING: RES4, RES5, RES6")
            populate_occup_type_by_percent(in_fc=in_fc, building_type="OTHER_RESIDENTIAL_BUILDING", 
                                           occup_types=["RES4", "RES5", "RES6"], percentages_dict=HI_PCTS)

            if verbose: print("Populating NON_RESIDENTIAL_BUILDING: REMAINING BUILDING TYPES")
            non_res_bld_list = ["COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
                                "COM10", "IND1", "IND2", "IND3", "IND4", "IND5", "IND6", "AGR1", "REL1",
                                "GOV1", "GOV2", "EDU1", "EDU2"]
            populate_occup_type_by_percent(in_fc=in_fc, building_type="NON_RESIDENTIAL_BUILDING", 
                                           occup_types=non_res_bld_list, percentages_dict=HI_PCTS)

            if verbose: print("Populating Specific Occupancy Field")
            populate_soccupid_field(in_fc=in_fc)                                              
        else:
            print(f"ERROR: {basket_type} was not found. Exiting...")
            sys.exit(1)

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        sys.exit(1)


if __name__ == '__main__':
    script_dir = Path(__file__).parent
    out_folder = os.path.join(script_dir.parent, "outputs")
    feature_class = os.path.join(
        out_folder, "Milliman_Uncorrelated","hi_tsu_unc_mb_2026_12_09.gdb","hi_tsu_unc_mb_points")

    main(in_fc=feature_class, basket_type="uncorrelated", verbose=True)
