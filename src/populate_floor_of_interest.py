"""
Filename: populate_floor_of_interest.py
Purpose: Populate the floor of interest fields and the coorsponding elevation fields
Author: Jesse Morgan
Date: 12/02/2026
Updates: None

Additional fields to calculate for BLDG_TYPE = RESIDENTIAL_UNIT only.
---------------------------------------------------------------------

1. Create a new field named "FLOOR_OF_INTEREST"  
    If CONSTR_CODE = 2, 5, or 6, (Masonry, Concrete, and Steel) THEN 
        randomly assign the "FLOOR_OF_INTEREST" based on a uniform distribution between 1 and 10. (Should be 10% for each value)
    If CONSTR_CODE = 1, (Frame) THEN
        randomly assign the "FLOOR_OF_INTEREST" based on a uniform distribution between 1 and 4. (Should be 25% for each value)

2. Create a new field named "NUM_STORIES_LEGACY" 
    Populate "NUM_STORIES_LEGACY" as "NUM_STORIES"

3. Replace "NUM_STORIES" with a new randomized distribution, similar to step 1 
    If CONSTR_CODE = 2, 5, or 6, (Masonry, Concrete, and Steel) THEN 
        randomly assign the number of stories based on a uniform distribution between 1 and 10. (Should be 10% for each value) 
    If CONSTR_CODE = 1, (Frame) THEN 
        randomly assign the number of stories based on a uniform distribution between 1 and 4. (Should be 25% for each value) 

4.  If "FLOOR_OF_INTEREST" is greater than "NUM_STORIES" THEN
        set the "FLOOR_OF_INTEREST" equal to "NUM_STORIES"

5. Create a new field named “FIRST_FLOOR_ELEV_LEGACY” 
    Populate “FIRST_FLOOR_ELEV_LEGACY” as “FIRST_FLOOR_ELEV” from Milliman Basket 

6. Replace “FIRST_FLOOR_ELEV” with the following equation 
    “NUM_STORIES” x 11(ft/story) + “FIRST_FLOOR_ELEV_LEGACY”

7. Create a new field named “FIRST_FLOOR_DELTA” 
    Calculate field to equal “FIRST_FLOOR_ELEV” minus (-) “FIRST_FLOOR_ELEV_LEGACY”. 
"""

import pandas as pd
import random
import os
import sys
from pathlib import Path
import arcpy
from arcpy.da import UpdateCursor

def add_fields(in_fc):
    """
    Add the required fields

    Arguments:
        in_fc - The feature class to update.

    Returns:
        None
    """
    fields_dict = {
        "FLOOR_OF_INTEREST": ["LONG"],
        "NUM_STORIES_LEGACY": ["LONG"],
        "FIRST_FLOOR_ELEV_LEGACY": ["LONG"],
        "FIRST_FLOOR_DELTA": ["LONG"]
        }

    try:
        # Get a list of current field names
        field_names = [field.name for field in arcpy.ListFields(in_fc)]

        # Iterate through the field name dictionary
        for field, values in fields_dict.items():

            # Delete the field if it already exists
            if field in field_names:
                arcpy.management.DeleteField(in_table=in_fc, drop_field=field)
            
            # Add the new field
            arcpy.management.AddField(in_table=in_fc, field_name=field, field_type=values[0])

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print(f"ERROR: Could not add the field '{field}'. Exiting...")
        sys.exit(1)            


def populate_with_random_value(in_fc, field, constr_codes, max_value):
    """
    Populate the column with a uniformaly distrubuted values between 1 and the max_value

    Arguments:
        in_fc - The feature class to update.
        field - The field to populate with the random value
        constr_codes - The CONSTR_CODE values to populate
        max_value - The maximum value of the range to values to populate

    Returns:
        None
    """
    try:
        # Select all rows that equal the CONSTR_CODE values
        selected_rows = arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=in_fc, 
            selection_type="NEW_SELECTION", 
            where_clause=f"BLDG_TYPE = 'RESIDENTIAL_UNIT' AND CONSTR_CODE IN {constr_codes}")

        # Get the count of selected rows
        row_count = int(arcpy.management.GetCount(selected_rows)[0])

        # Create an evenly distributed list of values 1 and the max_value
        foi_values = [i % max_value + 1 for i in range(row_count)]

        # Randomize the assignments
        random.shuffle(foi_values)

        # Update the rows with the randomized values
        counter = 0
        with UpdateCursor(in_table=selected_rows, field_names=[field]) as cursor:
            for row in cursor:
                row[0] = foi_values[counter]
                counter += 1
                cursor.updateRow(row)       

        # Clear the selection
        arcpy.management.SelectLayerByAttribute(in_layer_or_view=in_fc, selection_type="CLEAR_SELECTION")

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print(f"ERROR: Could not populate the '{field}' field. Exiting...")
        sys.exit(1)         


def populate_field_values(in_fc, source_field, target_field, constr_codes):
    """
    Populate the target field with the source field values

    Arguments:
        in_fc - The feature class to update.
        source_field - Source field
        target_field - Target field
        constr_code - The CONSTR_CODE values to select

    Returns:
        None
    """ 
    try:
        # Select all rows that equal the CONSTR_CODE values
        selected_rows = arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=in_fc, 
            selection_type="NEW_SELECTION", 
            where_clause=f"BLDG_TYPE = 'RESIDENTIAL_UNIT' AND CONSTR_CODE IN {constr_codes}")
        
        arcpy.management.CalculateField(
            in_table=selected_rows, 
            field=target_field, 
            expression=f"!{source_field}!", 
            expression_type="PYTHON3")

        # Clear the selection
        arcpy.management.SelectLayerByAttribute(in_layer_or_view=in_fc, selection_type="CLEAR_SELECTION")

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print(f"ERROR: Could not add the field '{target_field}'. Exiting...")
        sys.exit(1) 


def populate_first_floor_elev(in_fc, constr_codes):
    """
    Populate FIRST_FLOOR_ELEV with the following equation: 
        (NUM_STORIES x 11) + FIRST_FLOOR_ELEV_LEGACY

    Arguments:
        in_fc - The feature class to update.
        constr_code - The CONSTR_CODE values to select

    Returns:
        None
    """
    try:
        # Select all rows that equal the CONSTR_CODE values
        selected_rows = arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=in_fc, 
            selection_type="NEW_SELECTION", 
            where_clause=f"BLDG_TYPE = 'RESIDENTIAL_UNIT' AND CONSTR_CODE IN {constr_codes}")

        # Calculate the field
        arcpy.management.CalculateField(
            in_table=selected_rows, 
            field="FIRST_FLOOR_ELEV", 
            expression="(!NUM_STORIES! * 11) + !FIRST_FLOOR_ELEV_LEGACY!", 
            expression_type="PYTHON3")

        # Clear the selection
        arcpy.management.SelectLayerByAttribute(in_layer_or_view=in_fc, selection_type="CLEAR_SELECTION")        

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print(f"ERROR: Could not populate 'FIRST_FLOOR_ELEV' field. Exiting...")
        sys.exit(1)         


def populate_first_floor_delta(in_fc, constr_codes):
    """
    Populate FIRST_FLOOR_DELTA with the following equation: 
        FIRST_FLOOR_ELEV - FIRST_FLOOR_ELEV_LEGACY

    Arguments:
        in_fc - The feature class to update.
        constr_code - The CONSTR_CODE values to select

    Returns:
        None
    """
    try:
        # Select all rows that equal the CONSTR_CODE values
        selected_rows = arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=in_fc, 
            selection_type="NEW_SELECTION", 
            where_clause=f"BLDG_TYPE = 'RESIDENTIAL_UNIT' AND CONSTR_CODE IN {constr_codes}")

        # Calculate the field
        arcpy.management.CalculateField(
            in_table=selected_rows, 
            field="FIRST_FLOOR_DELTA", 
            expression="!FIRST_FLOOR_ELEV! - !FIRST_FLOOR_ELEV_LEGACY!", 
            expression_type="PYTHON3")

        # Clear the selection
        arcpy.management.SelectLayerByAttribute(in_layer_or_view=in_fc, selection_type="CLEAR_SELECTION")        

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print(f"ERROR: Could not populate 'FIRST_FLOOR_ELEV' field. Exiting...")
        sys.exit(1)         


def update_floor_of_interest(in_fc, constr_codes):
    """
    Update "FLOOR_OF_INTEREST".
    If "FLOOR_OF_INTEREST" is greater than "NUM_STORIES" then set the "FLOOR_OF_INTEREST" equal to "NUM_STORIES"

    Arguments:
        in_fc - The feature class to update.
        constr_code - The CONSTR_CODE values to select

    Returns:
        None
    """
    try:
        # Select all rows that equal the CONSTR_CODE values
        selected_rows = arcpy.management.SelectLayerByAttribute(
            in_layer_or_view=in_fc, 
            selection_type="NEW_SELECTION", 
            where_clause=f"BLDG_TYPE = 'RESIDENTIAL_UNIT' AND CONSTR_CODE IN {constr_codes} AND FLOOR_OF_INTEREST > NUM_STORIES")

        # Calculate the field
        arcpy.management.CalculateField(
            in_table=selected_rows, 
            field="FLOOR_OF_INTEREST", 
            expression="!NUM_STORIES!", 
            expression_type="PYTHON3")

        # Clear the selection
        arcpy.management.SelectLayerByAttribute(in_layer_or_view=in_fc, selection_type="CLEAR_SELECTION")          

    except arcpy.ExecuteError:
        print(arcpy.GetMessages())
        print(f"ERROR: Could not populate 'FIRST_FLOOR_ELEV' field. Exiting...")
        sys.exit(1)          


def main(in_fc):
    """
    Main function.

    Arguments:
        in_fc - Path to the feature class to process.

    Returns:
        None
    """
    # Add the needed fields
    add_fields(in_fc=in_fc)

    # Populate the Floor of Interest field for CONSTR_CODEs of 2, 5, 6
    populate_with_random_value(in_fc=in_fc, field="FLOOR_OF_INTEREST", constr_codes='(2,5,6)', max_value=10)

    # Populate the Floor of Interest field for CONSTR_CODE of 1
    populate_with_random_value(in_fc=in_fc, field="FLOOR_OF_INTEREST", constr_codes='(1)', max_value=4)

    # Populate NUM_STORIES_LEGACY
    populate_field_values(in_fc=in_fc, source_field="NUM_STORIES", target_field="NUM_STORIES_LEGACY", constr_codes='(1,2,5,6)')    

    # Populate the NUM_STORIES field for CONSTR_CODEs of 2, 5, 6
    populate_with_random_value(in_fc=in_fc, field="NUM_STORIES", constr_codes='(2,5,6)', max_value=10)

    # Populate the NUM_STORIES field for CONSTR_CODE of 1
    populate_with_random_value(in_fc=in_fc, field="NUM_STORIES", constr_codes='(1)', max_value=4)    

    # Update the FLOOR_OF_INTEREST if greater than the NUM_STORIES
    update_floor_of_interest(in_fc=in_fc, constr_codes='(1,2,5,6)')

    # Populate FIRST_FLOOR_ELEV_LEGACY 
    populate_field_values(in_fc=in_fc, source_field="FIRST_FLOOR_ELEV", target_field="FIRST_FLOOR_ELEV_LEGACY", constr_codes='(1,2,5,6)')

    # Populate FIRST_FLOOR_ELEV
    populate_first_floor_elev(in_fc=in_fc, constr_codes='(1,2,5,6)')

    # Populate FIRST_FLOOR_DELTA
    populate_first_floor_delta(in_fc=in_fc, constr_codes='(1,2,5,6)')


if __name__ == '__main__':
    script_dir = Path(__file__).parent
    out_folder = os.path.join(script_dir.parent, "outputs", "Milliman_Uncorrelated")
    feature_class = os.path.join(out_folder, "Hold.gdb\\HI_tsu_unc_mb")

    main(in_fc=feature_class)    