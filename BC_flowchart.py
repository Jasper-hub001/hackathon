import os
import xml.etree.ElementTree as ET
import zlib
import base64
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

def validate_bc_name(bc_name, workspace_path):
    """Validate if BC name exists in workspace"""
    bc_path = os.path.join(workspace_path, bc_name)
    if not os.path.exists(bc_path):
        raise ValueError(f"Error: BC '{bc_name}' not found in workspace")
    if not os.path.isdir(bc_path):
        raise ValueError(f"Error: '{bc_name}' is not a directory")
    return bc_path

def get_subdirectories(path, ignore_underscore=True):
    """Get subdirectories, optionally ignoring those starting with _"""
    try:
        items = os.listdir(path)
        subdirs = [item for item in items if os.path.isdir(os.path.join(path, item))]
        if ignore_underscore:
            subdirs = [d for d in subdirs if not d.startswith('_')]
        return subdirs
    except Exception as e:
        print(f"Error reading directory {path}: {e}")
        return []

def is_fc(folder_path):
    """Check if a folder is an FC by checking if it has a _src subfolder"""
    src_path = os.path.join(folder_path, '_src')
    return os.path.isdir(src_path)

def parse_pavast_interfaces(fc_path, fc_name):
    """
    Parse the pavast.xml file to extract export and import interfaces.
    Returns dict with 'export' and 'import' lists of interface names.
    """
    interfaces = {'export': [], 'import': []}
    
    # Find pavast file in _src folder
    src_path = os.path.join(fc_path, '_src')
    if not os.path.exists(src_path):
        return interfaces
    
    # Look for pavast.xml file (format: fcname_pavast.xml)
    pavast_file = None
    for file in os.listdir(src_path):
        if file.lower().endswith('_pavast.xml'):
            pavast_file = os.path.join(src_path, file)
            break
    
    if not pavast_file or not os.path.exists(pavast_file):
        return interfaces
    
    try:
        # Parse XML file
        tree = ET.parse(pavast_file)
        root = tree.getroot()
        
        # Find all SW-FEATURE-INTERFACE elements
        # Remove namespace if present
        for elem in root.iter():
            # Remove namespace from tag
            if '}' in elem.tag:
                elem.tag = elem.tag.split('}', 1)[1]
        
        # Find SW-FEATURE-INTERFACE sections
        for interface in root.iter('SW-FEATURE-INTERFACE'):
            category = interface.find('CATEGORY')
            if category is not None:
                category_text = category.text
                
                # Find all SW-VARIABLE-REF within this interface
                for var_ref in interface.iter('SW-VARIABLE-REF'):
                    if var_ref.text:
                        var_name = var_ref.text.strip()
                        if var_name:
                            if category_text == 'EXPORT':
                                interfaces['export'].append(var_name)
                            elif category_text == 'IMPORT':
                                interfaces['import'].append(var_name)
        
    except Exception as e:
        print(f"Warning: Could not parse pavast file for {fc_name}: {e}")
    
    return interfaces

def find_fcs_in_folder(folder_path, parent_mc, parent_gc=None):
    """
    Recursively find FCs in a folder.
    FC is identified by having a _src subfolder.
    Architecture: BC → MC → GC (optional) → FC
    """
    fc_list = []
    subfolders = get_subdirectories(folder_path, ignore_underscore=True)
    
    for subfolder in subfolders:
        subfolder_path = os.path.join(folder_path, subfolder)
        
        # Check if this is an FC (has _src subfolder)
        if is_fc(subfolder_path):
            # Parse interfaces from pavast file
            interfaces = parse_pavast_interfaces(subfolder_path, subfolder)
            
            fc_list.append({
                'mc': parent_mc,
                'gc': parent_gc if parent_gc else 'N/A',
                'fc': subfolder,
                'path': subfolder_path,
                'export': interfaces['export'],
                'import': interfaces['import']
            })
        else:
            # This might be a GC, look one level deeper
            deeper_fcs = find_fcs_in_folder(subfolder_path, parent_mc, parent_gc=subfolder)
            fc_list.extend(deeper_fcs)
    
    return fc_list

def plantuml_encode(plantuml_text):
    """Encode PlantUML text for URL"""
    zlibbed_str = zlib.compress(plantuml_text.encode('utf-8'))
    compressed_string = zlibbed_str[2:-4]
    
    plantuml_alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_'
    base64_string = base64.b64encode(compressed_string).decode('utf-8')
    
    # Convert to PlantUML encoding
    encoded = ''
    for i in range(0, len(base64_string), 3):
        if i + 2 < len(base64_string):
            b1 = base64_string[i]
            b2 = base64_string[i + 1]
            b3 = base64_string[i + 2]
            
            c1 = ord(b1) >> 2
            c2 = ((ord(b1) & 0x3) << 4) | (ord(b2) >> 4)
            c3 = ((ord(b2) & 0xF) << 2) | (ord(b3) >> 6)
            c4 = ord(b3) & 0x3F
            
            encoded += plantuml_alphabet[c1]
            encoded += plantuml_alphabet[c2]
            encoded += plantuml_alphabet[c3]
            encoded += plantuml_alphabet[c4]
    
    return encoded

def generate_png_from_plantuml(plantuml_code, output_path):
    """Generate PNG from PlantUML code using web service"""
    if not REQUESTS_AVAILABLE:
        print("Warning: requests library not available. PNG generation skipped.")
        return False
    
    try:
        # Use PlantUML web service
        encoded = plantuml_encode(plantuml_code)
        url = f"http://www.plantuml.com/plantuml/png/{encoded}"
        
        print(f"Generating PNG from PlantUML web service...")
        print(f"PlantUML URL: {url}")
        
        response = requests.get(url, timeout=30)
        if response.status_code == 200:
            with open(output_path, 'wb') as f:
                f.write(response.content)
            print(f"✓ PNG diagram saved: {output_path}")
            return True
        else:
            print(f"Warning: Failed to generate PNG (status code: {response.status_code})")
            return False
    except Exception as e:
        print(f"Warning: Could not generate PNG: {e}")
        return False

def find_fc_connections(fc_data):
    """
    Find connections between FCs based on matching export/import interfaces.
    Returns list of connections: [(from_fc, to_fc, interface_name), ...]
    """
    connections = []
    
    # Create a mapping of export interfaces to the FC that provides them
    export_map = {}
    for fc_info in fc_data:
        for export_var in fc_info['export']:
            if export_var not in export_map:
                export_map[export_var] = []
            export_map[export_var].append(fc_info['fc'])
    
    # For each FC, find which other FCs it imports from
    for fc_info in fc_data:
        for import_var in fc_info['import']:
            if import_var in export_map:
                # This import matches an export from another FC
                for exporting_fc in export_map[import_var]:
                    if exporting_fc != fc_info['fc']:  # Don't connect to self
                        connections.append({
                            'from': exporting_fc,
                            'to': fc_info['fc'],
                            'interface': import_var
                        })
    
    return connections

def generate_plantuml_flowchart(bc_name, fc_data, connections, workspace_path):
    """Generate PlantUML flowchart code"""
    
    # Start PlantUML diagram
    uml_lines = [
        "@startuml",
        f"title {bc_name} - Function Component Interaction Flowchart",
        "",
        "skinparam componentStyle rectangle",
        "skinparam shadowing false",
        "skinparam backgroundColor white",
        "skinparam component {",
        "  BorderColor Black",
        "  BorderThickness 2",
        "  FontSize 12",
        "  FontStyle bold",
        "}",
        "skinparam arrow {",
        "  Color Blue",
        "  Thickness 2",
        "}",
        ""
    ]
    
    # Group FCs by MC
    mc_groups = {}
    for fc_info in fc_data:
        mc = fc_info['mc']
        if mc not in mc_groups:
            mc_groups[mc] = []
        mc_groups[mc].append(fc_info)
    
    # Define FCs grouped by MC
    for mc, fcs in sorted(mc_groups.items()):
        uml_lines.append(f"package \"{mc}\" {{")
        for fc_info in fcs:
            fc = fc_info['fc']
            gc = fc_info['gc']
            if gc != 'N/A':
                label = f"{fc}\\n[{gc}]"
            else:
                label = fc
            uml_lines.append(f"  component \"{label}\" as {fc}")
        uml_lines.append("}")
        uml_lines.append("")
    
    # Add connections
    if connections:
        uml_lines.append("' Connections between FCs")
        
        # Group connections by FC pairs to avoid cluttering
        connection_summary = {}
        for conn in connections:
            key = (conn['from'], conn['to'])
            if key not in connection_summary:
                connection_summary[key] = []
            connection_summary[key].append(conn['interface'])
        
        # Add arrows with interface count
        for (from_fc, to_fc), interfaces in sorted(connection_summary.items()):
            interface_count = len(interfaces)
            if interface_count == 1:
                label = f"{interfaces[0]}"
            else:
                label = f"{interface_count} interfaces"
            
            # Limit label length
            if len(label) > 40:
                label = label[:37] + "..."
            
            uml_lines.append(f"{from_fc} --> {to_fc} : {label}")
    else:
        uml_lines.append("' No connections found between FCs")
    
    uml_lines.append("")
    uml_lines.append("@enduml")
    
    plantuml_code = '\n'.join(uml_lines)
    
    # Save PlantUML file
    output_filename = f"{bc_name}_flowchart.puml"
    output_path = os.path.join(workspace_path, output_filename)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(plantuml_code)
    
    print(f"\n✓ PlantUML flowchart created: {output_filename}")
    print(f"✓ Total FCs: {len(fc_data)}")
    print(f"✓ Total connections: {len(connections)}")
    
    # Generate PNG diagram
    png_filename = f"{bc_name}_flowchart.png"
    png_path = os.path.join(workspace_path, png_filename)
    
    if generate_png_from_plantuml(plantuml_code, png_path):
        print(f"\nDiagram successfully generated!")
    else:
        print(f"\nTo generate diagram manually:")
        print(f"  1. Install PlantUML: https://plantuml.com/download")
        print(f"  2. Run: plantuml {output_filename}")
        print(f"  3. Or use online: http://www.plantuml.com/plantuml/uml/")
    
    return output_path

def create_flowchart(bc_name, workspace_path):
    """Create PlantUML flowchart for BC showing FC interactions"""
    # Validate BC name
    bc_path = validate_bc_name(bc_name, workspace_path)
    print(f"BC validated: {bc_name}")
    
    # Get all MCs (Module Components - folders inside BC, excluding _ prefixed)
    mcs = get_subdirectories(bc_path, ignore_underscore=True)
    
    if not mcs:
        print(f"No MCs (Module Components) found in BC '{bc_name}'")
        return
    
    print(f"Found {len(mcs)} MCs: {', '.join(mcs)}")
    
    # Collect all FCs from all MCs
    fc_data = []
    for mc in mcs:
        mc_path = os.path.join(bc_path, mc)
        # Find all FCs within this MC (handling optional GC level)
        fcs = find_fcs_in_folder(mc_path, parent_mc=mc)
        fc_data.extend(fcs)
    
    if not fc_data:
        print(f"No FCs (Function Components) found in BC '{bc_name}'")
        return
    
    print(f"Found {len(fc_data)} FCs total")
    
    # Calculate total interfaces for info
    total_exports = sum(len(fc['export']) for fc in fc_data)
    total_imports = sum(len(fc['import']) for fc in fc_data)
    print(f"Total Export Interfaces: {total_exports}")
    print(f"Total Import Interfaces: {total_imports}")
    
    # Find connections between FCs
    print("\nAnalyzing FC interactions...")
    connections = find_fc_connections(fc_data)
    
    # Generate PlantUML flowchart
    generate_plantuml_flowchart(bc_name, fc_data, connections, workspace_path)

def main():
    """Main function to run the flowchart creator"""
    print("=" * 70)
    print("BC FlowChart Creator (PlantUML)")
    print("Architecture: BC → MC → GC (optional) → FC")
    print("FC is identified by having _src subfolder")
    print("=" * 70)
    
    # Ask for BC name from user
    bc_name = input("\nEnter BC version (Base Component) name: ").strip()
    
    if not bc_name:
        print("Error: BC name cannot be empty")
        return
    
    # Get current script directory as workspace
    workspace_path = os.path.dirname(os.path.abspath(__file__))
    
    print(f"Workspace path: {workspace_path}")
    
    try:
        create_flowchart(bc_name, workspace_path)
    except ValueError as e:
        print(f"\n{e}")
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
