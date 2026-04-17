import os
import matplotlib.pyplot as plt
import matplotlib.patches as patches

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
            fc_list.append({
                'mc': parent_mc,
                'gc': parent_gc if parent_gc else 'N/A',
                'fc': subfolder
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
    
    # Create the diagram
    fig, ax = plt.subplots(figsize=(14, max(8, len(fc_data) * 0.7)))
    
    # Calculate layout parameters
    box_width = 3.5
    box_height = 0.6
    x_start = 3.5
    y_start = 1.0
    y_spacing = 0.4
    
    # Define colors for different MCs
    colors = plt.cm.Set3(range(12))  # Use Set3 colormap
    mc_color_map = {mc: colors[i % 12] for i, mc in enumerate(sorted(set([item['mc'] for item in fc_data])))}
    
    # Draw rectangles for each FC
    current_y = y_start
    for i, fc_info in enumerate(fc_data):
        mc = fc_info['mc']
        gc = fc_info['gc']
        fc = fc_info['fc']
        
        # Draw rectangle box for FC
        rect = patches.Rectangle((x_start, current_y), box_width, box_height,
                                linewidth=2, edgecolor='black',
                                facecolor=mc_color_map[mc], alpha=0.6)
        ax.add_patch(rect)
        
        # Add FC name inside the box
        ax.text(x_start + box_width/2, current_y + box_height/2, fc,
               ha='center', va='center', fontsize=11, fontweight='bold',
               wrap=True)
        
        # Add MC and GC name labels on the left
        if gc != 'N/A':
            label_text = f"[{mc} → {gc}]"
        else:
            label_text = f"[{mc}]"
        ax.text(x_start - 0.2, current_y + box_height/2, label_text,
               ha='right', va='center', fontsize=9, style='italic',
               color='darkblue')
        
        current_y += box_height + y_spacing
    
    # Set axis limits
    ax.set_xlim(0, x_start + box_width + 2)
    ax.set_ylim(0, current_y + 1)
    ax.axis('off')
    
    # Add title
    plt.title(f'{bc_name}\nFunction Components (FC) Flow Diagram',
             fontsize=16, fontweight='bold', pad=20)
    
    # Add legend for MCs
    legend_y = current_y - 0.5
    legend_x = x_start + box_width + 0.5
    ax.text(legend_x, legend_y, "Module Components (MC):", 
           fontsize=10, fontweight='bold')
    
    legend_item_y = legend_y - 0.3
    for mc in sorted(mc_color_map.keys()):
        legend_rect = patches.Rectangle((legend_x, legend_item_y), 0.3, 0.2,
                                       facecolor=mc_color_map[mc], 
                                       edgecolor='black', linewidth=1)
        ax.add_patch(legend_rect)
        ax.text(legend_x + 0.4, legend_item_y + 0.1, mc,
               ha='left', va='center', fontsize=8)
        legend_item_y -= 0.3
    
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
