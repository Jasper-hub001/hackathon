# BC PlantUML Flowchart Generator

## Overview

This script generates PlantUML flowcharts for a BC (Base Component) by analyzing C code and interface definitions. It creates comprehensive visualizations showing:
- BC architecture with all Function Components (FCs)
- Interactions between FCs through interfaces
- Individual FC flowcharts with control flow details
- Main functions and processing logic for each FC

## Requirements

- Python 3.6 or higher
- Access to a BC directory structure with:
  - C source files (`*.c`) in `_src` folders
  - PAVAST interface files (`*_pavast.xml`) in `_src` folders

## BC Architecture

The script understands the following hierarchy:

```
BC (Base Component)
 └── MC (Module Component)
      └── GC (Group Component) [OPTIONAL]
           └── FC (Function Component)
                └── _src/
                     ├── fc_name.c          (C source code)
                     └── fc_name_pavast.xml (Interface definitions)
```

**Example:**
```
SpdCtl_120.12.0/              ← BC
 ├── SpdDem/                  ← MC
 │    └── DiaDem/             ← GC
 │         └── DLLR/          ← FC
 │              └── _src/
 │                   ├── dllr.c
 │                   └── dllr_pavast.xml
 └── SpdIfc/                  ← MC
      └── LLRMR/              ← FC (no GC layer)
           └── _src/
                ├── llrmr.c
                └── llrmr_pavast.xml
```

## Usage

### Interactive Mode

Run the script and follow the prompts:

```bash
python generate_bc_plantuml.py
```

The script will:
1. Display available BCs in the current workspace
2. Ask you to enter a BC name (or press Enter to use the first available)
3. Scan the BC structure for all FCs
4. Parse C code and interface definitions
5. Generate PlantUML files

### Example Session

```
======================================================================
PlantUML BC Flowchart Generator
======================================================================

Available BCs in workspace:
  1. SpdCtl_120.12.0
  2. BrkCtl_100.5.0

Enter BC name (or press Enter to use first available): SpdCtl_120.12.0

✓ BC found: C:\workspace\SpdCtl_120.12.0

Scanning BC structure...
✓ Found 8 FCs:
  ✓ SpdDem → DLLR [DiaDem]
  ✓ SpdDem → DLLRIR [DiaDem]
  ✓ SpdIfc → LLRMR
  ✓ SpdIfc → SpdCtl_Adpr
  ✓ SpdLeg → NMAXMD
  ✓ SpdLoHi → NSTST [HLSDem]
  ✓ SpdLoHi → LLRNSTAT [SetPnt]
  ✓ SpdLoHi → NSPTS [SetPnt]

Generating PlantUML files...
✓ Architecture diagram: SpdCtl_120.12.0_architecture.puml
✓ Detailed flowcharts: SpdCtl_120.12.0_flowcharts.puml

======================================================================
SUCCESS! PlantUML files generated.
======================================================================
```

## Output Files

The script generates two PlantUML files:

### 1. `{BC_NAME}_architecture.puml`

**Architecture and Interaction Diagram**

This file contains:
- **Component Diagram**: All FCs organized by MC packages
- **Function Details**: Notes showing main functions for each FC
- **Control Flow Statistics**: Number of if/switch/for/while statements
- **Inter-FC Connections**: Arrows showing interfaces between FCs

**Features:**
- FCs grouped by Module Component (MC)
- Group Component (GC) shown in component labels
- Interface names labeled on connections
- Multiple interfaces shown as count (e.g., "15 interfaces")

### 2. `{BC_NAME}_flowcharts.puml`

**Detailed Function Component Flowcharts**

This file contains:
- **Activity Diagrams**: Individual flowcharts for each FC
- **Main Functions**: Processing functions (Proc_*, Init_*, Main_*)
- **Control Flow**: Decision nodes showing conditional logic
- **External Calls**: References to other FCs

## How It Works

### 1. C Code Parsing

The script analyzes C files to extract:

- **Function Definitions**: Using regex pattern for function signatures
  ```c
  void FC_Name_Proc_10ms(void)  // Detected
  int Calculate_Value(int x)    // Detected
  ```

- **Control Flow Structures**: Counts of:
  - `if` statements
  - `switch` cases
  - `for` loops
  - `while` loops

- **External Function Calls**: Pattern `FCNAME_FunctionName()`
  ```c
  DLLR_Calculate();       // Call to DLLR FC
  LLRMR_GetValue();       // Call to LLRMR FC
  ```

### 2. PAVAST Interface Parsing

The script reads `*_pavast.xml` files to extract:

- **Export Interfaces**: Variables/signals provided by the FC
- **Import Interfaces**: Variables/signals used from other FCs

Example PAVAST structure:
```xml
<SW-FEATURE-INTERFACE>
  <CATEGORY>EXPORT</CATEGORY>
  <SW-VARIABLE-REF>SpdGov_tqResvLgtCtrl</SW-VARIABLE-REF>
</SW-FEATURE-INTERFACE>
```

### 3. Connection Detection

Connections between FCs are established when:
- An FC's IMPORT interface matches another FC's EXPORT interface
- Or when direct function calls are detected in C code

## Viewing the Generated Diagrams

### Online PlantUML Server

1. Go to http://www.plantuml.com/plantuml/uml/
2. Copy the contents of the `.puml` file
3. Paste into the text area
4. Click "Submit" to view the diagram

### VS Code PlantUML Extension

1. Install the PlantUML extension in VS Code
2. Open the `.puml` file
3. Press `Alt+D` to preview the diagram
4. Right-click and select "Export Current Diagram" to save as PNG/SVG

### Local PlantUML Installation

```bash
# Install Java (required)
# Download plantuml.jar

# Generate PNG
java -jar plantuml.jar SpdCtl_120.12.0_architecture.puml

# Generate SVG
java -jar plantuml.jar -tsvg SpdCtl_120.12.0_architecture.puml
```

## Customization

### Modifying the Script

You can customize the script behavior by editing:

1. **Function Display Limit**: Change how many functions to show in notes
   ```python
   func_display = functions[:5]  # Line ~240: Show first 5 functions
   ```

2. **Interface Label Format**: Adjust how interface connections are labeled
   ```python
   if interface_count > 0:  # Line ~280-290
       # Customize label format here
   ```

3. **PlantUML Styling**: Modify the skinparam settings
   ```python
   skinparam component {  # Line ~145-150
     BorderColor Black
     BorderThickness 2
     # Add custom styling
   }
   ```

## Troubleshooting

### "BC not found in workspace"

- Ensure you're running the script from the correct directory
- The BC folder should be in the same directory as the script
- Check that the BC folder name matches exactly (case-sensitive)

### "No FCs found in BC"

- Verify the BC structure follows the expected hierarchy
- Each FC must have a `_src` subfolder
- Check that folders don't all start with `_` (these are ignored)

### "C file not found for FC"

- Ensure the C file exists: `_src/fcname.c`
- File name should match FC folder name (case-insensitive)
- The FC will still be included in the diagram, just without function details

### "No connections shown"

- Verify `*_pavast.xml` files exist in `_src` folders
- Check that XML files contain SW-FEATURE-INTERFACE elements
- Ensure EXPORT/IMPORT categories are properly defined

## Examples

### Input Structure

```
SpdCtl_120.12.0/
├── SpdDem/
│   └── DiaDem/
│       ├── DLLR/
│       │   └── _src/
│       │       ├── dllr.c
│       │       └── dllr_pavast.xml
│       └── DLLRIR/
│           └── _src/
│               ├── dllrir.c
│               └── dllrir_pavast.xml
└── SpdIfc/
    └── LLRMR/
        └── _src/
            ├── llrmr.c
            └── llrmr_pavast.xml
```

### Generated Output

**Architecture Diagram (`_architecture.puml`):**
```plantuml
@startuml
title SpdCtl_120.12.0 - Architecture and Flow Diagram

package "SpdDem" {
  component "DLLR\n[DiaDem]" as DLLR
  note right of DLLR
    Main Functions:
    • DLLR_Proc_100ms()
    • DLLR_Proc_50ms()
    ----
    Control Flow:
    • 403 if statements
    • 4 switch cases
  end note
  
  component "DLLRIR\n[DiaDem]" as DLLRIR
}

package "SpdIfc" {
  component "LLRMR" as LLRMR
}

DLLR --> DLLRIR : 15 interfaces
LLRMR --> DLLR : SpdGov_tqResvLgtCtrl
@enduml
```

## Advanced Features

### Filtering FCs

To analyze only specific MCs, modify the `find_fcs_in_bc()` function:

```python
def find_fcs_in_bc(bc_path, mc_filter=None):
    # ...
    for mc in mcs:
        if mc_filter and mc not in mc_filter:
            continue  # Skip unwanted MCs
        # ...
```

### Export Statistics

Add statistics generation:

```python
# After generating PlantUML
total_functions = sum(len(fc['c_data']['functions']) 
                     for fc in fc_list if fc['c_data'])
print(f"Total functions analyzed: {total_functions}")
```

## Contributing

To extend the script:

1. Add new parsing capabilities in `parse_c_file()`
2. Extend interface detection in `parse_pavast_interfaces()`
3. Customize PlantUML generation in `generate_plantuml()`
4. Add new diagram types with additional generation functions

## License

Internal tool for BC analysis and documentation.

## Support

For issues or questions, contact the development team or refer to:
- PlantUML documentation: https://plantuml.com/
- BC architecture guidelines: [Internal documentation]
