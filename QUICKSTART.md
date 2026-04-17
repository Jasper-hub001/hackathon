# Quick Start Guide - BC PlantUML Generator

## Installation & Setup

### Prerequisites
```bash
# Ensure Python 3.6+ is installed
python --version

# Navigate to your workspace directory containing BC folders
cd C:\Users\YourName\Tasks\Hackathon
```

### Directory Structure Check
Your workspace should contain BC folders like this:
```
workspace/
├── generate_bc_plantuml.py    ← The script
└── SpdCtl_120.12.0/           ← Your BC folder
    ├── SpdDem/                ← MC (Module Component)
    │   └── DiaDem/            ← GC (Group Component)
    │       └── DLLR/          ← FC (Function Component)
    │           └── _src/
    │               ├── dllr.c
    │               └── dllr_pavast.xml
    └── SpdIfc/                ← Another MC
        └── LLRMR/             ← FC (no GC)
            └── _src/
                ├── llrmr.c
                └── llrmr_pavast.xml
```

## Running the Script

### Step 1: Execute the Script
```bash
python generate_bc_plantuml.py
```

### Step 2: Choose Your BC
You'll see a menu like this:
```
======================================================================
PlantUML BC Flowchart Generator
======================================================================

Available BCs in workspace:
  1. .venv
  2. SpdCtl_120.12.0

Enter BC name (or press Enter to use first available): 
```

**Options:**
- Type the BC name: `SpdCtl_120.12.0`
- Or just press **Enter** to use the first available BC

### Step 3: Wait for Processing
The script will:
```
✓ BC found: C:\workspace\SpdCtl_120.12.0

Scanning BC structure...
✓ Found 8 FCs:
  ✓ SpdDem → DLLR [DiaDem]
  ✓ SpdDem → DLLRIR [DiaDem]
  ... (more FCs)

Generating PlantUML files...
✓ Architecture diagram: SpdCtl_120.12.0_architecture.puml
✓ Detailed flowcharts: SpdCtl_120.12.0_flowcharts.puml

SUCCESS! PlantUML files generated.
```

### Step 4: View the Diagrams

**Option A: Online Viewer (Easiest)**
1. Open http://www.plantuml.com/plantuml/uml/
2. Open the generated `.puml` file in a text editor
3. Copy all content
4. Paste into the PlantUML web interface
5. Click "Submit"

**Option B: VS Code Extension**
1. Install "PlantUML" extension in VS Code
2. Open the `.puml` file
3. Press `Alt+D` to preview
4. Right-click → "Export Current Diagram" to save as image

## What You Get

### File 1: `{BC_NAME}_architecture.puml`
**Architecture & Interactions**
- Shows all FCs in your BC
- Lists main functions for each FC
- Shows control flow statistics (if/switch/for/while counts)
- Displays connections between FCs with interface names

**Best for:**
- Understanding BC structure
- Seeing which FCs communicate with each other
- Reviewing interface dependencies

### File 2: `{BC_NAME}_flowcharts.puml`
**Detailed FC Flowcharts**
- Shows processing flow for each FC
- Displays main functions (Proc_*, Init_*, Main_*)
- Includes decision points (if/switch)
- Shows calls to other FCs

**Best for:**
- Understanding individual FC logic
- Seeing processing sequences
- Reviewing FC workflows

## Common Use Cases

### 1. First-Time BC Analysis
```bash
# Run the script
python generate_bc_plantuml.py

# Enter BC name when prompted
> SpdCtl_120.12.0

# Open architecture file to understand structure
# Then open flowcharts file for detailed FC logic
```

### 2. Quick BC Overview
```bash
# Run with default (first BC)
python generate_bc_plantuml.py
# Just press Enter when prompted

# View architecture diagram only
```

### 3. Sharing BC Documentation
```bash
# Generate diagrams
python generate_bc_plantuml.py

# Export to PNG using PlantUML online or VS Code
# Share the PNG images with your team
```

## Tips & Tricks

### ✅ Best Practices
- Run from workspace root directory
- Ensure all `_src` folders contain .c and *_pavast.xml files
- Use descriptive BC names
- Keep workspace structure consistent

### ⚠️ Common Issues

**Issue:** "BC not found"
```bash
# Solution: Check you're in the right directory
pwd  # or cd on Windows
# Navigate to where your BC folder is located
```

**Issue:** "No FCs found"
```bash
# Solution: Verify folder structure
# Each FC must have a _src subfolder with .c file
# Example: SpdCtl_120.12.0/SpdDem/DiaDem/DLLR/_src/dllr.c
```

**Issue:** "No connections shown"
```bash
# Solution: Check for *_pavast.xml files
# Connections come from interface definitions in these files
# Ensure EXPORT/IMPORT sections exist in the XML
```

## Example Output

### Console Output
```
======================================================================
PlantUML BC Flowchart Generator
======================================================================

Available BCs in workspace:
  1. SpdCtl_120.12.0

Enter BC name (or press Enter to use first available): [Enter]
Using: SpdCtl_120.12.0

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

Generated files:
  1. SpdCtl_120.12.0_architecture.puml - BC architecture and FC interactions
  2. SpdCtl_120.12.0_flowcharts.puml - Detailed FC flowcharts

You can view these using:
  - PlantUML online: http://www.plantuml.com/plantuml/uml/
  - VS Code PlantUML extension
  - Local PlantUML installation
```

### Generated Files
```
workspace/
├── generate_bc_plantuml.py
├── SpdCtl_120.12.0/
├── SpdCtl_120.12.0_architecture.puml    ← NEW!
└── SpdCtl_120.12.0_flowcharts.puml      ← NEW!
```

## Next Steps

1. **Review Architecture Diagram**
   - Understand BC component structure
   - Identify MC groupings
   - Review FC interactions

2. **Analyze Flowcharts**
   - Study individual FC logic
   - Understand processing sequences
   - Review function calls

3. **Export Diagrams**
   - Generate PNG/SVG for documentation
   - Share with team members
   - Include in design reviews

4. **Iterate**
   - Update C code or interfaces
   - Re-run script to regenerate diagrams
   - Track architectural changes

## Getting Help

### Script Information
```bash
# View script help (if implemented)
python generate_bc_plantuml.py --help
```

### PlantUML Resources
- Online Editor: http://www.plantuml.com/plantuml/uml/
- Documentation: https://plantuml.com/
- VS Code Extension: Search "PlantUML" in Extensions marketplace

### Support
For issues with:
- **Script errors**: Check console output for warnings
- **Missing files**: Verify BC folder structure
- **PlantUML rendering**: Try online viewer first
- **Interface connections**: Check *_pavast.xml files exist

## Summary

```bash
# Complete workflow in 3 commands:
cd /path/to/workspace                    # Navigate to workspace
python generate_bc_plantuml.py           # Run script
# Open generated .puml files in PlantUML viewer
```

**That's it!** You now have comprehensive BC flowcharts ready to view and share.
