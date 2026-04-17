import os
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import xml.etree.ElementTree as ET
import re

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

def create_flow_diagram(bc_name, workspace_path):
    """Create flow diagram for BC showing all FCs"""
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
    
    # Create the diagram with proper sizing for 2cm interface spacing
    # At 300 DPI: 2cm = 0.7874 inches ≈ 236 pixels
    # Adjust figure height to accommodate larger spacing
    fig, ax = plt.subplots(figsize=(28, max(20, len(fc_data) * 6)))
    
    # Calculate layout parameters
    box_width = 5.0
    min_box_height = 3.0
    x_start = 8.0
    y_start = 3.0
    y_spacing = 3.5
    interface_line_length = 2.5
    interface_spacing = 2.4  # Approximately 2cm vertical spacing at 300 DPI
    
    # Define colors for different MCs
    colors = plt.cm.Set3(range(12))  # Use Set3 colormap
    mc_color_map = {mc: colors[i % 12] for i, mc in enumerate(sorted(set([item['mc'] for item in fc_data])))}
    
    # Draw rectangles for each FC with interfaces
    current_y = y_start
    for i, fc_info in enumerate(fc_data):
        mc = fc_info['mc']
        gc = fc_info['gc']
        fc = fc_info['fc']
        export_interfaces = fc_info['export']
        import_interfaces = fc_info['import']
        
        # Calculate box height based on number of interfaces with 2cm spacing
        max_interfaces = max(len(export_interfaces), len(import_interfaces), 1)
        box_height = max(min_box_height, max_interfaces * interface_spacing + 1.5)
        
        # Draw rectangle box for FC
        rect = patches.Rectangle((x_start, current_y), box_width, box_height,
                                linewidth=3, edgecolor='black',
                                facecolor=mc_color_map[mc], alpha=0.6)
        ax.add_patch(rect)
        
        # Add FC name inside the box
        ax.text(x_start + box_width/2, current_y + box_height/2, fc,
               ha='center', va='center', fontsize=14, fontweight='bold',
               wrap=True)
        
        # Add MC and GC name labels at the bottom of the box
        if gc != 'N/A':
            label_text = f"[{mc} → {gc}]"
        else:
            label_text = f"[{mc}]"
        ax.text(x_start + box_width/2, current_y - 0.4, label_text,
               ha='center', va='top', fontsize=10, style='italic',
               color='darkblue', fontweight='bold')
        
        # Draw IMPORT interfaces on the left side
        if import_interfaces:
            import_start_y = current_y + (box_height - (len(import_interfaces) - 1) * interface_spacing) / 2
            for idx, import_var in enumerate(import_interfaces):
                interface_y = import_start_y + idx * interface_spacing
                # Draw line from left
                ax.plot([x_start - interface_line_length, x_start], 
                       [interface_y, interface_y],
                       color='blue', linewidth=2.5, marker='>', markersize=8)
                # Add interface name
                ax.text(x_start - interface_line_length - 0.2, interface_y, 
                       import_var, ha='right', va='center', fontsize=9,
                       color='blue', fontweight='bold')
        
        # Draw EXPORT interfaces on the right side
        if export_interfaces:
            export_start_y = current_y + (box_height - (len(export_interfaces) - 1) * interface_spacing) / 2
            for idx, export_var in enumerate(export_interfaces):
                interface_y = export_start_y + idx * interface_spacing
                # Draw line to right
                ax.plot([x_start + box_width, x_start + box_width + interface_line_length], 
                       [interface_y, interface_y],
                       color='red', linewidth=2.5, marker='>', markersize=8)
                # Add interface name
                ax.text(x_start + box_width + interface_line_length + 0.2, interface_y, 
                       export_var, ha='left', va='center', fontsize=9,
                       color='red', fontweight='bold')
        
        current_y += box_height + y_spacing
    
    # Set axis limits (accommodate interface lines and labels)
    ax.set_xlim(0, x_start + box_width + interface_line_length + 5)
    ax.set_ylim(0, current_y + 2)
    ax.axis('off')
    
    # Add title
    plt.title(f'{bc_name}\nFunction Components (FC) Flow Diagram with Interfaces',
             fontsize=20, fontweight='bold', pad=30)
    
    # Add legend for MCs and interface info
    legend_y = y_start + 1.0
    legend_x = 1.0
    ax.text(legend_x, legend_y, "Module Components (MC):", 
           fontsize=12, fontweight='bold')
    
    legend_item_y = legend_y - 0.6
    for mc in sorted(mc_color_map.keys()):
        legend_rect = patches.Rectangle((legend_x, legend_item_y), 0.5, 0.3,
                                       facecolor=mc_color_map[mc], 
                                       edgecolor='black', linewidth=2)
        ax.add_patch(legend_rect)
        ax.text(legend_x + 0.6, legend_item_y + 0.15, mc,
               ha='left', va='center', fontsize=10)
        legend_item_y -= 0.5
    
    # Add interface legend
    legend_item_y -= 0.5
    ax.text(legend_x, legend_item_y, "Interfaces:", 
           fontsize=12, fontweight='bold')
    legend_item_y -= 0.5
    ax.plot([legend_x, legend_x + 0.5], [legend_item_y + 0.15, legend_item_y + 0.15],
           color='blue', linewidth=2.5, marker='>', markersize=8)
    ax.text(legend_x + 0.6, legend_item_y + 0.15, 'Import (left)',
           ha='left', va='center', fontsize=10, color='blue', fontweight='bold')
    legend_item_y -= 0.5
    ax.plot([legend_x, legend_x + 0.5], [legend_item_y + 0.15, legend_item_y + 0.15],
           color='red', linewidth=2.5, marker='>', markersize=8)
    ax.text(legend_x + 0.6, legend_item_y + 0.15, 'Export (right)',
           ha='left', va='center', fontsize=10, color='red', fontweight='bold')
    
    # Save the diagram
    output_filename = f"{bc_name}_flow_diagram.png"
    plt.tight_layout()
    plt.savefig(output_filename, dpi=300, bbox_inches='tight', facecolor='white')
    print(f"\n✓ Flow diagram created successfully: {output_filename}")
    print(f"✓ Total FCs displayed: {len(fc_data)}")
    plt.close()

def main():
    """Main function to run the flow diagram creator"""
    print("=" * 60)
    print("BC Flow Diagram Creator")
    print("Architecture: BC → MC → GC (optional) → FC")
    print("FC is identified by having _src subfolder")
    print("=" * 60)
    
    # Ask for BC name from user
    bc_name = input("\nEnter BC (Base Component) name: ").strip()
    
    if not bc_name:
        print("Error: BC name cannot be empty")
        return
    
    # Get current script directory as workspace
    workspace_path = os.path.dirname(os.path.abspath(__file__))
    
    print(f"Workspace path: {workspace_path}")
    
    try:
        create_flow_diagram(bc_name, workspace_path)
    except ValueError as e:
        print(f"\n{e}")
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
