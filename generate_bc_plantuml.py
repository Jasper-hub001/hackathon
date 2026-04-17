"""
Script to generate PlantUML flowchart for a BC (Base Component) by analyzing C code
Architecture: BC → MC → GC (optional) → FC
"""

import os
import re
import sys
import xml.etree.ElementTree as ET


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


def find_c_file(fc_path, fc_name):
    """Find the C file in the FC's _src folder"""
    src_path = os.path.join(fc_path, '_src')
    if not os.path.exists(src_path):
        return None
    
    # Look for .c file matching the FC name (case insensitive)
    fc_name_lower = fc_name.lower()
    for file in os.listdir(src_path):
        if file.lower() == f"{fc_name_lower}.c":
            return os.path.join(src_path, file)
    
    return None


def parse_c_file(c_file_path):
    """
    Parse C file to extract:
    - Function definitions with their code bodies
    - Control flow structures with actual conditions
    - Function calls to other modules
    """
    if not os.path.exists(c_file_path):
        return None
    
    try:
        with open(c_file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        # Remove comments to avoid false positives
        content_no_comments = re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)
        content_no_comments = re.sub(r'//.*?$', '', content_no_comments, flags=re.MULTILINE)
        
        # Extract function definitions (void/int/etc function_name(...))
        function_pattern = r'^\s*(?:void|int|uint\w*|sint\w*|float|double|bool)\s+(\w+)\s*\([^)]*\)\s*\{'
        functions = re.findall(function_pattern, content_no_comments, re.MULTILINE)
        
        # Extract detailed function bodies
        function_details = parse_function_bodies(content_no_comments, functions)
        
        # Extract external FC calls (pattern: OTHERFCNAME_FunctionName)
        fc_call_pattern = r'\b([A-Z][A-Z0-9_]+?)_[a-zA-Z]\w*\s*\('
        fc_calls = re.findall(fc_call_pattern, content_no_comments)
        
        # Count control flow structures
        if_count = len(re.findall(r'\bif\s*\(', content_no_comments))
        while_count = len(re.findall(r'\bwhile\s*\(', content_no_comments))
        for_count = len(re.findall(r'\bfor\s*\(', content_no_comments))
        switch_count = len(re.findall(r'\bswitch\s*\(', content_no_comments))
        
        return {
            'functions': list(set(functions)),  # Remove duplicates
            'function_details': function_details,  # Detailed function logic
            'fc_calls': list(set([fc.upper() for fc in fc_calls])),  # Normalize to uppercase
            'control_flow': {
                'if': if_count,
                'while': while_count,
                'for': for_count,
                'switch': switch_count
            }
        }
    
    except Exception as e:
        print(f"Warning: Could not parse C file {c_file_path}: {e}")
        return None


def parse_function_bodies(content, function_names):
    """
    Parse function bodies to extract actual logic flow.
    Returns dict: {function_name: [logic_steps]}
    """
    function_details = {}
    
    for func_name in function_names:
        # Find function start
        func_start_pattern = rf'\b{re.escape(func_name)}\s*\([^)]*\)\s*\{{'
        match = re.search(func_start_pattern, content)
        
        if match:
            # Extract function body by matching braces
            start_pos = match.end() - 1  # Position of opening brace
            body = extract_braced_content(content, start_pos)
            
            if body:
                logic_steps = extract_logic_from_body(body)
                function_details[func_name] = logic_steps
    
    return function_details


def extract_braced_content(content, start_pos):
    """
    Extract content within matching braces starting from start_pos.
    Handles nested braces correctly.
    """
    brace_count = 0
    body = ""
    i = start_pos
    
    while i < len(content):
        char = content[i]
        
        if char == '{':
            brace_count += 1
            if brace_count > 1:  # Don't include the first opening brace
                body += char
        elif char == '}':
            brace_count -= 1
            if brace_count == 0:  # Found matching closing brace
                return body
            body += char
        else:
            if brace_count > 0:
                body += char
        
        i += 1
    
    return body


def extract_logic_from_body(body):
    """
    Extract logical steps from function body:
    - if conditions
    - assignments
    - function calls
    - switch cases
    """
    steps = []
    
    # Remove preprocessor directives but keep line structure
    lines = []
    for line in body.split('\n'):
        stripped = line.strip()
        if stripped and not stripped.startswith('#'):
            lines.append(stripped)
    
    i = 0
    while i < len(lines):
        line = lines[i]
        
        # Skip empty lines and braces
        if not line or line == '}' or line == '{':
            i += 1
            continue
        
        # Extract if statements with conditions
        if_match = re.match(r'if\s*\((.+?)\)\s*(?:\{|$)', line)
        if not if_match:
            # Try multi-line if condition
            if line.startswith('if') and '(' in line and ')' not in line:
                full_condition = line
                j = i + 1
                while j < len(lines) and ')' not in full_condition:
                    full_condition += ' ' + lines[j]
                    j += 1
                if_match = re.match(r'if\s*\((.+?)\)', full_condition)
                if if_match:
                    i = j - 1
        
        if if_match:
            condition = if_match.group(1).strip()
            condition = clean_condition(condition)
            steps.append({
                'type': 'if',
                'condition': condition
            })
            i += 1
            continue
        
        # Extract else if
        elif_match = re.match(r'else\s+if\s*\((.+?)\)', line)
        if elif_match:
            condition = elif_match.group(1).strip()
            condition = clean_condition(condition)
            steps.append({
                'type': 'else_if',
                'condition': condition
            })
            i += 1
            continue
        
        # Extract else
        if re.match(r'else\s*(?:\{|$)', line):
            steps.append({
                'type': 'else'
            })
            i += 1
            continue
        
        # Extract switch statements
        switch_match = re.match(r'switch\s*\((.+?)\)', line)
        if switch_match:
            variable = switch_match.group(1).strip()
            steps.append({
                'type': 'switch',
                'variable': variable
            })
            i += 1
            continue
        
        # Extract case statements
        case_match = re.match(r'case\s+(.+?):', line)
        if case_match:
            case_value = case_match.group(1).strip()
            steps.append({
                'type': 'case',
                'value': case_value
            })
            i += 1
            continue
        
        # Extract variable assignments
        # Look for pattern: variable = value;
        assign_match = re.match(r'[\(\s]*(\w+)\s*=\s*([^;=]+);', line)
        if assign_match and '==' not in line and '!=' not in line and '>=' not in line and '<=' not in line:
            var_name = assign_match.group(1).strip()
            value = assign_match.group(2).strip()
            # Remove outer parentheses
            value = re.sub(r'^\(+|\)+$', '', value)
            # Limit length for readability
            if len(value) > 60:
                value = value[:60] + '...'
            steps.append({
                'type': 'assignment',
                'variable': var_name,
                'value': value
            })
            i += 1
            continue
        
        # Extract function calls (function_name(...);)
        func_call_match = re.match(r'([\w_]+)\s*\([^)]*\)\s*;', line)
        if func_call_match:
            func_name = func_call_match.group(1)
            # Skip common keywords
            if func_name not in ['if', 'while', 'for', 'switch', 'return']:
                steps.append({
                    'type': 'function_call',
                    'function': func_name
                })
            i += 1
            continue
        
        # Extract while loops
        while_match = re.match(r'while\s*\((.+?)\)', line)
        if while_match:
            condition = while_match.group(1).strip()
            condition = clean_condition(condition)
            steps.append({
                'type': 'while',
                'condition': condition
            })
            i += 1
            continue
        
        # Extract for loops
        for_match = re.match(r'for\s*\((.+?)\)', line)
        if for_match:
            loop_params = for_match.group(1).strip()
            if len(loop_params) > 50:
                loop_params = loop_params[:50] + '...'
            steps.append({
                'type': 'for',
                'params': loop_params
            })
            i += 1
            continue
        
        # Extract return statements
        return_match = re.match(r'return\s+(.+?);', line)
        if return_match:
            value = return_match.group(1).strip()
            if len(value) > 40:
                value = value[:40] + '...'
            steps.append({
                'type': 'return',
                'value': value
            })
            i += 1
            continue
        
        i += 1
    
    return steps


def clean_condition(condition):
    """Clean up condition text for better readability"""
    # Remove extra parentheses
    condition = condition.strip()
    # Limit length
    if len(condition) > 80:
        condition = condition[:80] + '...'
    return condition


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


def find_fcs_in_bc(bc_path):
    """
    Find all FCs in a BC.
    Architecture: BC → MC → GC (optional) → FC
    """
    fc_list = []
    
    # Get all MCs (first level subdirectories)
    mcs = get_subdirectories(bc_path, ignore_underscore=True)
    
    for mc in mcs:
        mc_path = os.path.join(bc_path, mc)
        
        # Check subdirectories for FCs or GCs
        subfolders = get_subdirectories(mc_path, ignore_underscore=True)
        
        for subfolder in subfolders:
            subfolder_path = os.path.join(mc_path, subfolder)
            
            # Check if this is an FC (has _src subfolder)
            if is_fc(subfolder_path):
                # Direct FC under MC (no GC layer)
                fc_info = process_fc(subfolder_path, subfolder, mc, None)
                if fc_info:
                    fc_list.append(fc_info)
            else:
                # This is a GC, look for FCs one level deeper
                gc_fcs = get_subdirectories(subfolder_path, ignore_underscore=True)
                for fc_name in gc_fcs:
                    fc_path = os.path.join(subfolder_path, fc_name)
                    if is_fc(fc_path):
                        fc_info = process_fc(fc_path, fc_name, mc, subfolder)
                        if fc_info:
                            fc_list.append(fc_info)
    
    return fc_list


def process_fc(fc_path, fc_name, mc_name, gc_name):
    """Process a single FC to extract information"""
    c_file = find_c_file(fc_path, fc_name)
    
    if not c_file:
        print(f"Warning: C file not found for FC {fc_name}")
        c_data = None
    else:
        c_data = parse_c_file(c_file)
    
    # Parse pavast interfaces
    interfaces = parse_pavast_interfaces(fc_path, fc_name)
    
    return {
        'fc': fc_name,
        'mc': mc_name,
        'gc': gc_name if gc_name else 'N/A',
        'c_file': c_file,
        'c_data': c_data,
        'export': interfaces['export'],
        'import': interfaces['import']
    }


def generate_plantuml(bc_name, fc_list):
    """Generate PlantUML code for the BC"""
    
    # Replace dots with underscores for PlantUML diagram name compatibility
    diagram_name = bc_name.replace('.', '_')
    
    plantuml_code = f"""@startuml {diagram_name}_architecture
title {bc_name} - Architecture and Flow Diagram

skinparam componentStyle rectangle
skinparam shadowing false
skinparam backgroundColor white
skinparam component {{
  BorderColor Black
  BorderThickness 2
  FontSize 11
}}
skinparam arrow {{
  Color Blue
  Thickness 2
}}
skinparam note {{
  BackgroundColor LightYellow
  BorderColor Black
}}

"""
    
    # Group FCs by MC
    mcs = {}
    for fc_info in fc_list:
        mc = fc_info['mc']
        if mc not in mcs:
            mcs[mc] = []
        mcs[mc].append(fc_info)
    
    # Generate component packages by MC
    for mc_name, fcs in mcs.items():
        plantuml_code += f'package "{mc_name}" {{\n'
        
        for fc_info in fcs:
            fc_name = fc_info['fc']
            gc_name = fc_info['gc']
            
            # Component label with GC info if present
            if gc_name != 'N/A':
                label = f"{fc_name}\\n[{gc_name}]"
            else:
                label = fc_name
            
            plantuml_code += f'  component "{label}" as {fc_name}\n'
            
            # Add note with function details if C data is available
            if fc_info['c_data'] and fc_info['c_data']['functions']:
                functions = fc_info['c_data']['functions']
                control = fc_info['c_data']['control_flow']
                
                # Limit functions shown to avoid clutter
                func_display = functions[:5]
                more_funcs = len(functions) - 5
                
                note_text = f'  note right of {fc_name}\n'
                note_text += f'    <b>Main Functions:</b>\n'
                for func in func_display:
                    note_text += f'    • {func}()\n'
                if more_funcs > 0:
                    note_text += f'    ... and {more_funcs} more\n'
                note_text += f'    ----\n'
                note_text += f'    Control Flow:\n'
                if control['if'] > 0:
                    note_text += f'    • {control["if"]} if statements\n'
                if control['switch'] > 0:
                    note_text += f'    • {control["switch"]} switch cases\n'
                if control['for'] > 0:
                    note_text += f'    • {control["for"]} for loops\n'
                if control['while'] > 0:
                    note_text += f'    • {control["while"]} while loops\n'
                note_text += '  end note\n'
                
                plantuml_code += note_text
        
        plantuml_code += '}\n\n'
    
    # Generate connections based on FC calls AND interface matching
    plantuml_code += "' Inter-FC Connections\n"
    connections = {}  # Use dict to track connection details: (from, to) -> [interface_names]
    
    # 1. Connections from direct function calls
    for fc_info in fc_list:
        if fc_info['c_data'] and fc_info['c_data']['fc_calls']:
            caller_fc = fc_info['fc']
            
            for called_fc in fc_info['c_data']['fc_calls']:
                # Check if called FC exists in our FC list
                if any(fc['fc'] == called_fc for fc in fc_list):
                    if caller_fc != called_fc:  # Avoid self-references
                        key = (caller_fc, called_fc)
                        if key not in connections:
                            connections[key] = []
                        connections[key].append("function_call")
    
    # 2. Connections from interface matching (import/export)
    # Create a mapping of export interfaces to the FC that provides them
    export_map = {}
    for fc_info in fc_list:
        for export_var in fc_info['export']:
            if export_var not in export_map:
                export_map[export_var] = []
            export_map[export_var].append(fc_info['fc'])
    
    # For each FC, find which other FCs it imports from
    for fc_info in fc_list:
        for import_var in fc_info['import']:
            if import_var in export_map:
                # This import matches an export from another FC
                for exporting_fc in export_map[import_var]:
                    if exporting_fc != fc_info['fc']:  # Don't connect to self
                        key = (exporting_fc, fc_info['fc'])
                        if key not in connections:
                            connections[key] = []
                        connections[key].append(import_var)
    
    # Add connections to PlantUML with labels
    for (from_fc, to_fc), labels in sorted(connections.items()):
        # Count unique interfaces (excluding function_call)
        interface_count = len([l for l in labels if l != "function_call"])
        
        if interface_count > 0:
            if interface_count == 1:
                label_text = f" : {labels[0]}"
            elif interface_count <= 3:
                label_text = f" : {', '.join([l for l in labels if l != 'function_call'][:3])}"
            else:
                label_text = f" : {interface_count} interfaces"
        else:
            label_text = ""
        
        plantuml_code += f'{from_fc} --> {to_fc}{label_text}\n'
    
    plantuml_code += '\n@enduml\n'
    
    return plantuml_code


def generate_detailed_fc_flowcharts(bc_name, fc_list):
    """Generate high-level functional flowcharts explaining what the code does"""
    
    # Replace dots with underscores for PlantUML diagram name compatibility
    diagram_name = bc_name.replace('.', '_')
    
    plantuml_code = f"""@startuml {diagram_name}_flowcharts
title {bc_name} - Functional Logic Flowcharts

skinparam activityStyle uml2
skinparam shadowing false
skinparam defaultTextAlignment left
skinparam ArrowColor #2C3E50
skinparam ActivityBackgroundColor #ECF0F1
skinparam ActivityBorderColor #34495E

"""
    
    for fc_info in fc_list:
        if not fc_info['c_data'] or not fc_info['c_data']['functions']:
            continue
        
        fc_name = fc_info['fc']
        mc_name = fc_info['mc']
        functions = fc_info['c_data']['functions']
        function_details = fc_info['c_data'].get('function_details', {})
        
        # Get module purpose description
        module_purpose = get_module_purpose(fc_name)
        
        plantuml_code += f"partition \"{fc_name} - {mc_name} Module\" {{\n"
        plantuml_code += f"  note right\n"
        plantuml_code += f"    **Module Purpose:**\n"
        plantuml_code += f"    {module_purpose}\n"
        plantuml_code += f"  end note\n"
        plantuml_code += f"  start\n"
        
        # Generate high-level functional description
        plantuml_code += generate_functional_flow(fc_name, functions, function_details, indent="  ")
        
        plantuml_code += f"  stop\n"
        plantuml_code += "}\n\n"
    
    plantuml_code += "@enduml\n"
    
    return plantuml_code


def generate_functional_flow(fc_name, functions, function_details, indent="  "):
    """Generate high-level functional flow explaining what the module does"""
    flow_code = ""
    
    # Analyze all functions to understand the module's purpose
    has_init = any('Init' in f or 'Ini' in f for f in functions)
    has_processing = any('Proc' in f for f in functions)
    has_calc = any('Calc' in f or 'Comp' in f for f in functions)
    has_reset = any('Reset' in f or 'Clear' in f for f in functions)
    
    # Group functions by type
    init_funcs = [f for f in functions if 'Init' in f or 'Ini' in f]
    proc_funcs = [f for f in functions if 'Proc' in f]
    
    # Generate functional description based on analysis
    if has_init:
        flow_code += f"{indent}:Initialize module variables and state;\n"
        flow_code += f"{indent}note right\n"
        flow_code += f"{indent}  Functions: {', '.join(init_funcs[:3])}\n"
        flow_code += f"{indent}end note\n"
    
    # Analyze main processing logic
    all_logic_steps = []
    for func in proc_funcs[:2]:  # Analyze first 2 processing functions
        if func in function_details:
            all_logic_steps.extend(function_details[func])
    
    if all_logic_steps:
        functional_blocks = analyze_and_summarize_logic(all_logic_steps, fc_name)
        for block in functional_blocks:
            flow_code += generate_functional_block(block, indent)
    else:
        flow_code += f"{indent}:Execute {fc_name} processing logic;\n"
    
    return flow_code


def get_variable_description(var_name):
    """Get functional description of a variable based on naming conventions"""
    var_lower = var_name.lower()
    
    # Boolean flags
    if var_name.startswith('B_') or var_name.startswith('b_'):
        if 'reset' in var_lower:
            return f"{var_name} (Reset flag/trigger)"
        elif 'clear' in var_lower:
            return f"{var_name} (Clear/initialization flag)"
        elif 'enable' in var_lower or 'actv' in var_lower:
            return f"{var_name} (Enable/active status)"
        elif 'valid' in var_lower:
            return f"{var_name} (Validity flag)"
        else:
            return f"{var_name} (Boolean flag)"
    
    # Speed/RPM related
    if any(term in var_lower for term in ['neng', 'nmot', 'speed', 'rpm', 'nstat']):
        if 'diff' in var_lower or 'delta' in var_lower:
            return f"{var_name} (Speed difference/deviation)"
        elif 'set' in var_lower or 'des' in var_lower:
            return f"{var_name} (Target/desired speed)"
        elif 'max' in var_lower:
            return f"{var_name} (Maximum speed limit)"
        elif 'min' in var_lower:
            return f"{var_name} (Minimum speed limit)"
        else:
            return f"{var_name} (Engine/motor speed)"
    
    # Torque related
    if any(term in var_lower for term in ['torque', 'trq', 'tq']):
        if 'resv' in var_lower or 'reserve' in var_lower:
            return f"{var_name} (Torque reserve)"
        elif 'set' in var_lower:
            return f"{var_name} (Target torque)"
        elif 'limit' in var_lower or 'lim' in var_lower:
            return f"{var_name} (Torque limit)"
        elif 'flt' in var_lower or 'filter' in var_lower:
            return f"{var_name} (Filtered torque)"
        else:
            return f"{var_name} (Torque value)"
    
    # Temperature
    if any(term in var_lower for term in ['temp', 'teng', 'tcool']):
        return f"{var_name} (Temperature)"
    
    # Time/Duration
    if var_name.startswith('t') and any(term in var_lower for term in ['time', 'delay', 'ti']):
        return f"{var_name} (Time/duration)"
    
    # Limits
    if any(term in var_lower for term in ['limit', 'lim', 'max', 'min', 'thres']):
        return f"{var_name} (Limit/threshold)"
    
    # Factors/multipliers
    if 'fac' in var_lower or 'factor' in var_lower:
        return f"{var_name} (Factor/multiplier)"
    
    # State
    if 'state' in var_lower or 'st' in var_lower:
        return f"{var_name} (State/status)"
    
    return var_name


def get_module_purpose(module_name):
    """Get functional purpose of a module based on its name"""
    name_upper = module_name.upper()
    
    purpose_map = {
        'DLLR': 'Drag Limit Load Reserve - manages speed reserve and engine drag limiting',
        'DLLRIR': 'Drag Limit Re-initialization - handles reset and initialization of drag limit',
        'LLRMR': 'Load Limit Reserve Manager - manages torque reserve for longitudinal control',
        'SPDCTL_ADPR': 'Speed Control Adapter - interfaces between speed control and other systems',
        'NMAXMD': 'N-Maximum Management - monitors and manages maximum engine speed protection',
        'NSTST': 'N-Static Target Speed - manages static target speed setpoints',
        'LLRNSTAT': 'Load Limit Reserve N-Static - manages reserve for static speed control',
        'NSPTS': 'N-Setpoint Target Speed - calculates and manages speed setpoints'
    }
    
    return purpose_map.get(name_upper, f'{module_name} module')


def get_calculation_purpose(fc_name, variables):
    """Get functional purpose of calculations based on module and variables"""
    fc_upper = fc_name.upper()
    
    if 'DLLR' in fc_upper:
        return "Calculates engine drag limits and speed reserves to prevent engine over-speed and maintain smooth speed transitions"
    elif 'LLRMR' in fc_upper:
        return "Calculates longitudinal torque reserves needed for vehicle acceleration and speed control"
    elif 'SPDCTL' in fc_upper or 'ADPR' in fc_upper:
        return "Converts and adapts speed control signals between different control units"
    elif 'NMAX' in fc_upper:
        return "Monitors engine speed and triggers protection mechanisms if maximum speed is exceeded"
    elif 'NSTST' in fc_upper:
        return "Determines target idle speed based on engine temperature and operating conditions"
    elif 'LLRNSTAT' in fc_upper:
        return "Manages torque reserves for maintaining stable idle and low-speed operation"
    elif 'NSPTS' in fc_upper:
        return "Calculates speed setpoints for idle speed control after engine start"
    
    # Analyze variables to infer purpose
    var_text = ' '.join(variables).lower()
    if 'speed' in var_text or 'nmot' in var_text or 'neng' in var_text:
        return "Performs speed-related calculations for engine control"
    elif 'torque' in var_text or 'trq' in var_text:
        return "Performs torque-related calculations for engine control"
    
    return "Performs control calculations"


def analyze_and_summarize_logic(logic_steps, fc_name):
    """Analyze logic steps and create high-level functional blocks with specific details"""
    functional_blocks = []
    
    # Count different types of operations
    conditionals = [s for s in logic_steps if s.get('type') == 'if']
    assignments = [s for s in logic_steps if s.get('type') == 'assignment']
    function_calls = [s for s in logic_steps if s.get('type') == 'function_call']
    
    # Analyze patterns in the code
    state_checks = [c for c in conditionals if 'stSub' in c.get('condition', '') or 'state' in c.get('condition', '').lower()]
    reset_checks = [c for c in conditionals if 'reset' in c.get('condition', '').lower() or 'clear' in c.get('condition', '').lower()]
    calculation_assignments = [a for a in assignments if any(op in a.get('value', '') for op in ['Mul_', 'Div_', 'Add_', 'Sub_', 'limit'])]
    
    # Extract specific variables being calculated
    calculated_vars = []
    for assign in calculation_assignments[:10]:  # Limit to first 10
        var_name = assign.get('variable', '')
        if var_name and len(var_name) < 30:  # Reasonable length
            calculated_vars.append(var_name)
    
    # Generate functional description blocks with specific details
    if state_checks:
        # Extract actual state conditions
        state_conditions = []
        for check in state_checks[:3]:  # First 3 state checks
            condition = check.get('condition', '')
            if condition and len(condition) < 80:
                # Clean up and explain the condition
                clean_cond = condition.replace('!=', '≠').replace('==', '=').replace('&&', 'AND').replace('||', 'OR')
                
                # Add explanation
                if 'SYC_DRIVE' in condition:
                    state_conditions.append((clean_cond, 'System not in normal driving mode'))
                elif 'state' in condition.lower():
                    state_conditions.append((clean_cond, 'System state validation'))
                else:
                    state_conditions.append((clean_cond, 'Operational condition check'))
        
        functional_blocks.append({
            'type': 'state_check',
            'description': 'Check system state and operating mode',
            'conditions': state_conditions,
            'details': 'Ensures system is in correct mode before executing control logic'
        })
    
    if reset_checks:
        # Extract actual reset conditions
        reset_conditions = []
        reset_vars = []
        for check in reset_checks[:3]:
            condition = check.get('condition', '')
            if condition and len(condition) < 60:
                clean_cond = condition.replace('!=', '≠').replace('==', '=')
                
                # Extract variable name and explain it
                if 'B_' in condition:
                    var_name = condition.split()[0].strip('()')
                    var_desc = get_variable_description(var_name)
                    reset_conditions.append((clean_cond, var_desc))
                    reset_vars.append(var_name)
                else:
                    reset_conditions.append((clean_cond, 'Reset/clear condition'))
        
        functional_blocks.append({
            'type': 'conditional',
            'condition': 'Reset/Initialization Required?',
            'true_action': 'Reset module variables to safe default values and clear state',
            'false_action': 'Continue with normal control operation',
            'details': reset_conditions,
            'explanation': 'Resets control parameters when system restarts or conditions change (e.g., drive mode exit)'
        })
    
    if calculation_assignments:
        # Categorize calculations
        multiplications = [a for a in calculation_assignments if 'Mul_' in a.get('value', '')]
        divisions = [a for a in calculation_assignments if 'Div_' in a.get('value', '')]
        additions = [a for a in calculation_assignments if 'Add_' in a.get('value', '')]
        subtractions = [a for a in calculation_assignments if 'Sub_' in a.get('value', '')]
        limit_ops = [a for a in calculation_assignments if 'limit' in a.get('value', '')]
        
        calc_summary = []
        if multiplications:
            calc_summary.append(f'{len(multiplications)} multiply')
        if divisions:
            calc_summary.append(f'{len(divisions)} divide')
        if additions:
            calc_summary.append(f'{len(additions)} add')
        if subtractions:
            calc_summary.append(f'{len(subtractions)} subtract')
        if limit_ops:
            calc_summary.append(f'{len(limit_ops)} limit/range check')
        
        # Get functional description of variables
        var_descriptions = [get_variable_description(v) for v in calculated_vars[:5]]
        
        functional_blocks.append({
            'type': 'calculation',
            'description': f'Calculate {fc_name} Control Parameters',
            'variables': var_descriptions,
            'operations': calc_summary,
            'purpose': get_calculation_purpose(fc_name, calculated_vars),
            'details': f'Operations: {" + ".join(calc_summary)}' if calc_summary else f'{len(calculation_assignments)} calculations'
        })
    
    if function_calls:
        called_modules = set()
        called_functions = []
        for call in function_calls[:10]:  # First 10 function calls
            func_name = call.get('function', '')
            if func_name and len(func_name) < 40:
                called_functions.append(func_name)
                # Extract module name from function call pattern
                if '_' in func_name:
                    module = func_name.split('_')[0]
                    called_modules.add(module)
        
        if called_functions:
            functional_blocks.append({
                'type': 'interaction',
                'description': 'Interface with other modules/functions',
                'functions': called_functions[:5],  # Show first 5 functions
                'modules': list(called_modules)[:5],
                'details': f'Key functions: {", ".join(called_functions[:3])}'
            })
    
    # Analyze specific control logic patterns
    speed_related = [a for a in assignments if any(term in a.get('variable', '').lower() for term in ['speed', 'neng', 'nmot', 'rpm'])]
    torque_related = [a for a in assignments if any(term in a.get('variable', '').lower() for term in ['torque', 'trq', 'tq'])]
    limit_related = [a for a in assignments if any(term in a.get('variable', '').lower() for term in ['limit', 'min', 'max', 'thres'])]
    
    if speed_related:
        functional_blocks.append({
            'type': 'control',
            'description': 'Speed Control Processing',
            'variables': [a.get('variable', '') for a in speed_related[:3]],
            'details': f'Processes speed-related parameters: {", ".join([a.get("variable", "")[:20] for a in speed_related[:3]])}'
        })
    
    if torque_related:
        functional_blocks.append({
            'type': 'control',
            'description': 'Torque Control Processing',
            'variables': [a.get('variable', '') for a in torque_related[:3]],
            'details': f'Processes torque parameters: {", ".join([a.get("variable", "")[:20] for a in torque_related[:3]])}'
        })
    
    # If no specific patterns found, create a generic block
    if not functional_blocks:
        functional_blocks.append({
            'type': 'process',
            'description': f'Execute {fc_name} control logic',
            'details': f'{len(logic_steps)} operations total'
        })
    
    return functional_blocks


def generate_functional_block(block, indent="  "):
    """Generate PlantUML code for a functional block with detailed information"""
    block_type = block.get('type')
    code = ""
    
    if block_type == 'state_check':
        desc = block.get('description', 'Check system state')
        conditions = block.get('conditions', [])
        details = block.get('details', '')
        
        code += f"{indent}:Check Operating Mode and System State;\n"
        code += f"{indent}note right\n"
        code += f"{indent}  **Purpose:** {details}\n"
        if conditions:
            code += f"{indent}  **Validation Checks:**\n"
            for cond_tuple in conditions[:3]:
                if isinstance(cond_tuple, tuple):
                    cond, explanation = cond_tuple
                    code += f"{indent}  • {cond}\n"
                    code += f"{indent}    ({explanation})\n"
                else:
                    code += f"{indent}  • {cond_tuple}\n"
        code += f"{indent}end note\n"
        code += f"{indent}if (System State Valid?) then (yes)\n"
        code += f"{indent}  :Continue to execute module logic;\n"
        code += f"{indent}  note right\n"
        code += f"{indent}    **What happens when proceeding:**\n"
        code += f"{indent}    • Execute reset/initialization checks\n"
        code += f"{indent}    • Perform control calculations\n"
        code += f"{indent}    • Update output variables\n"
        code += f"{indent}    • Interface with other modules\n"
        code += f"{indent}    • Provide control signals/values\n"
        code += f"{indent}    ---\n"
        code += f"{indent}    This means the function continues\n"
        code += f"{indent}    to the next flowchart steps below\n"
        code += f"{indent}  end note\n"
        code += f"{indent}else (no)\n"
        code += f"{indent}  :Exit function immediately - No processing;\n"
        code += f"{indent}  note right\n"
        code += f"{indent}    **What happens:**\n"
        code += f"{indent}    • Function returns without executing any logic\n"
        code += f"{indent}    • All variables retain their previous values\n"
        code += f"{indent}    • No calculations or updates performed\n"
        code += f"{indent}    **Why:** Safety mechanism - control logic only\n"
        code += f"{indent}    runs when vehicle is in active DRIVE mode\n"
        code += f"{indent}  end note\n"
        code += f"{indent}endif\n"
    
    elif block_type == 'conditional':
        condition = block.get('condition', 'Condition')
        true_action = block.get('true_action', 'Action')
        false_action = block.get('false_action', 'Continue')
        details = block.get('details', [])
        explanation = block.get('explanation', '')
        
        code += f"{indent}if ({condition}) then (yes)\n"
        code += f"{indent}  :Reset module to safe state;\n"
        code += f"{indent}  note right\n"
        if explanation:
            code += f"{indent}    **Why:** {explanation}\n"
            code += f"{indent}    ---\n"
        code += f"{indent}    **Actions performed:**\n"
        code += f"{indent}    • Set control variables to zero/safe defaults\n"
        code += f"{indent}    • Clear accumulated values and counters\n"
        code += f"{indent}    • Reset filters and delay timers\n"
        code += f"{indent}    • Prepare for fresh calculation cycle\n"
        if details:
            code += f"{indent}    ---\n"
            code += f"{indent}    **Trigger Conditions:**\n"
            for detail_tuple in details[:3]:
                if isinstance(detail_tuple, tuple):
                    cond, var_desc = detail_tuple
                    code += f"{indent}    • {cond}\n"
                    code += f"{indent}      {var_desc}\n"
                elif detail_tuple:
                    code += f"{indent}    • {detail_tuple}\n"
        code += f"{indent}  end note\n"
        code += f"{indent}else (no)\n"
        code += f"{indent}  :Continue with normal control operation;\n"
        code += f"{indent}  note right\n"
        code += f"{indent}    **What this means:**\n"
        code += f"{indent}    • No reset is needed\n"
        code += f"{indent}    • Use existing variable values\n"
        code += f"{indent}    • Continue to next calculation step\n"
        code += f"{indent}    • Maintains continuity from previous cycle\n"
        code += f"{indent}  end note\n"
        code += f"{indent}endif\n"
    
    elif block_type == 'calculation':
        desc = block.get('description')
        variables = block.get('variables', [])
        operations = block.get('operations', [])
        purpose = block.get('purpose', '')
        details = block.get('details', '')
        
        code += f"{indent}:{desc};\n"
        code += f"{indent}note right\n"
        if purpose:
            code += f"{indent}  **Functional Purpose:**\n"
            code += f"{indent}  {purpose}\n"
            code += f"{indent}  ---\n"
        if variables:
            code += f"{indent}  **Key Output Variables:**\n"
            for var in variables[:5]:
                code += f"{indent}  • {var}\n"
            code += f"{indent}  ---\n"
        if operations:
            code += f"{indent}  **Processing Details:**\n"
            code += f"{indent}  {details}\n"
            code += f"{indent}  ---\n"
            code += f"{indent}  **What this means:**\n"
            code += f"{indent}  • Multiply: Scale values (e.g., convert units, apply gains)\n"
            code += f"{indent}  • Divide: Normalize or calculate ratios\n"
            code += f"{indent}  • Add/Subtract: Compute differences, errors, corrections\n"
            code += f"{indent}  • Limit checks: Prevent out-of-range values (safety)\n"
        elif details:
            code += f"{indent}  {details}\n"
        code += f"{indent}end note\n"
    
    elif block_type == 'interaction':
        desc = block.get('description')
        functions = block.get('functions', [])
        modules = block.get('modules', [])
        
        code += f"{indent}:{desc};\n"
        code += f"{indent}note right\n"
        code += f"{indent}  **Purpose:** Exchange data and coordinate\n"
        code += f"{indent}  with other control modules\n"
        code += f"{indent}  ---\n"
        if functions:
            code += f"{indent}  **Function Calls:**\n"
            for func in functions[:5]:
                # Add explanation for common function patterns
                if 'Search' in func or 'Get' in func:
                    code += f"{indent}  • {func}()\n"
                    code += f"{indent}    → Lookup calibration data from tables/maps\n"
                elif 'EEPROM' in func or 'write' in func.lower():
                    code += f"{indent}  • {func}()\n"
                    code += f"{indent}    → Store data to non-volatile memory\n"
                elif 'UNUSED' in func:
                    code += f"{indent}  • {func}()\n"
                    code += f"{indent}    → Placeholder (parameter not used)\n"
                else:
                    code += f"{indent}  • {func}()\n"
            code += f"{indent}  ---\n"
        if modules:
            code += f"{indent}  **Connected Modules:** {', '.join(modules)}\n"
        code += f"{indent}  **Data Flow:**\n"
        code += f"{indent}  Input: Read sensor values, calibration tables\n"
        code += f"{indent}  Output: Provide calculated results to other modules\n"
        code += f"{indent}end note\n"
    
    elif block_type == 'control':
        desc = block.get('description')
        variables = block.get('variables', [])
        details = block.get('details', '')
        
        code += f"{indent}:{desc};\n"
        if variables or details:
            code += f"{indent}note right\n"
            if 'Speed' in desc:
                code += f"{indent}  **Purpose:** Monitor and regulate engine/motor\n"
                code += f"{indent}  rotation speed to maintain target values\n"
            elif 'Torque' in desc:
                code += f"{indent}  **Purpose:** Calculate and reserve engine torque\n"
                code += f"{indent}  needed for vehicle acceleration and control\n"
            if variables:
                code += f"{indent}  ---\n"
                code += f"{indent}  **Key Parameters Processed:**\n"
                for var in variables[:4]:
                    if var:
                        var_desc = get_variable_description(var)
                        code += f"{indent}  • {var_desc}\n"
            if 'Speed' in desc:
                code += f"{indent}  ---\n"
                code += f"{indent}  **Example Operations:**\n"
                code += f"{indent}  • Calculate speed difference (actual vs target)\n"
                code += f"{indent}  • Apply filters to remove noise\n"
                code += f"{indent}  • Determine control corrections needed\n"
            elif 'Torque' in desc:
                code += f"{indent}  ---\n"
                code += f"{indent}  **Example Operations:**\n"
                code += f"{indent}  • Calculate available torque reserve\n"
                code += f"{indent}  • Apply limits based on operating conditions\n"
                code += f"{indent}  • Provide reserve for quick acceleration\n"
            code += f"{indent}end note\n"
    
    else:  # generic process
        desc = block.get('description')
        details = block.get('details', '')
        code += f"{indent}:{desc};\n"
        if details:
            code += f"{indent}note right: {details}\n"
    
    return code


def generate_logic_flow_old(logic_steps, indent="  ", max_steps=25):
    """Old function - kept for reference but not used"""
    flow_code = ""
    step_count = 0
    if_depth = 0
    
    for step in logic_steps:
        if step_count >= max_steps:
            # Close all open if blocks before adding truncation note
            while if_depth > 0:
                if_depth -= 1
                prefix = "  " * if_depth
                flow_code += f"{indent}{prefix}endif\n"
            flow_code += f"{indent}note right\n"
            flow_code += f"{indent}  ... remaining logic ({len(logic_steps) - step_count} more steps)\n"
            flow_code += f"{indent}end note\n"
            break
        
        step_type = step.get('type')
        
        if step_type == 'if':
            condition = step.get('condition', 'condition')
            # Escape special PlantUML characters
            condition = escape_plantuml(condition)
            # Add appropriate indentation based on current if depth (for nested ifs)
            prefix = "  " * if_depth
            flow_code += f"{indent}{prefix}if ({condition}) then (yes)\n"
            if_depth += 1
            step_count += 1
        
        elif step_type == 'else_if':
            # elseif should be at same level as current if
            if if_depth > 0:
                prefix = "  " * (if_depth - 1)
                flow_code += f"{indent}{prefix}elseif ({escape_plantuml(step.get('condition', 'condition'))}) then (yes)\n"
            step_count += 1
        
        elif step_type == 'else':
            if if_depth > 0:
                prefix = "  " * (if_depth - 1)
                flow_code += f"{indent}{prefix}else (no)\n"
        
        elif step_type == 'assignment':
            var_name = step.get('variable', '')
            value = step.get('value', '')
            value = escape_plantuml(value)
            # Add appropriate indentation based on if depth
            prefix = "  " * if_depth
            flow_code += f"{indent}{prefix}:{var_name} = {value};\n"
            step_count += 1
        
        elif step_type == 'function_call':
            func_name = step.get('function', '')
            prefix = "  " * if_depth
            flow_code += f"{indent}{prefix}:Call {func_name}();\n"
            step_count += 1
        
        elif step_type == 'switch':
            variable = step.get('variable', '')
            variable = escape_plantuml(variable)
            flow_code += f"{indent}switch ({variable})\n"
            step_count += 1
        
        elif step_type == 'case':
            case_value = step.get('value', '')
            case_value = escape_plantuml(case_value)
            flow_code += f"{indent}case ( {case_value} )\n"
            flow_code += f"{indent}  :Handle {case_value};\n"
            step_count += 1
        
        elif step_type == 'while':
            condition = step.get('condition', 'condition')
            condition = escape_plantuml(condition)
            flow_code += f"{indent}while ({condition}) is (true)\n"
            flow_code += f"{indent}  :Execute loop;\n"
            flow_code += f"{indent}endwhile (false)\n"
            step_count += 1
        
        elif step_type == 'for':
            params = step.get('params', '')
            params = escape_plantuml(params)
            prefix = "  " * if_depth
            flow_code += f"{indent}{prefix}:For loop: {params};\n"
            step_count += 1
        
        elif step_type == 'return':
            value = step.get('value', '')
            value = escape_plantuml(value)
            prefix = "  " * if_depth
            flow_code += f"{indent}{prefix}:Return {value};\n"
            step_count += 1
    
    # Close any open if blocks at the end
    while if_depth > 0:
        if_depth -= 1
        prefix = "  " * if_depth
        flow_code += f"{indent}{prefix}endif\n"
    
    return flow_code


def escape_plantuml(text):
    """Escape special PlantUML characters"""
    if not text:
        return text
    # Replace special characters that can break PlantUML
    text = text.replace('|', '\\|')
    text = text.replace(']', '\\]')
    text = text.replace('[', '\\[')
    text = text.replace(';', '\\;')
    # Limit length
    if len(text) > 100:
        text = text[:100] + '...'
    return text


def main():
    """Main function to run the script"""
    
    # Get workspace path (current directory or parent)
    workspace_path = os.getcwd()
    
    print("=" * 70)
    print("PlantUML BC Flowchart Generator")
    print("=" * 70)
    print()
    
    # Ask user for BC name
    print("Available BCs in workspace:")
    subdirs = get_subdirectories(workspace_path, ignore_underscore=True)
    
    # Filter for potential BCs (directories that might contain MC subdirectories)
    potential_bcs = []
    for subdir in subdirs:
        subdir_path = os.path.join(workspace_path, subdir)
        # Check if it has subdirectories (potential MCs)
        if get_subdirectories(subdir_path, ignore_underscore=True):
            potential_bcs.append(subdir)
    
    if potential_bcs:
        for i, bc in enumerate(potential_bcs, 1):
            print(f"  {i}. {bc}")
        print()
    
    bc_name = input("Enter BC name (or press Enter to use first available): ").strip()
    
    if not bc_name and potential_bcs:
        bc_name = potential_bcs[0]
        print(f"Using: {bc_name}")
    
    if not bc_name:
        print("Error: No BC name provided")
        sys.exit(1)
    
    try:
        # Validate BC
        bc_path = validate_bc_name(bc_name, workspace_path)
        print(f"\n✓ BC found: {bc_path}")
        
        # Find all FCs
        print("\nScanning BC structure...")
        fc_list = find_fcs_in_bc(bc_path)
        
        if not fc_list:
            print("Error: No FCs found in BC")
            sys.exit(1)
        
        print(f"✓ Found {len(fc_list)} FCs:")
        for fc_info in fc_list:
            gc_str = f" [{fc_info['gc']}]" if fc_info['gc'] != 'N/A' else ""
            c_status = "✓" if fc_info['c_file'] else "✗"
            print(f"  {c_status} {fc_info['mc']} → {fc_info['fc']}{gc_str}")
        
        # Generate PlantUML files
        print("\nGenerating PlantUML files...")
        
        # 1. Architecture and interaction diagram
        plantuml_arch = generate_plantuml(bc_name, fc_list)
        arch_filename = f"{bc_name}_architecture.puml"
        with open(arch_filename, 'w', encoding='utf-8') as f:
            f.write(plantuml_arch)
        print(f"✓ Architecture diagram: {arch_filename}")
        
        # 2. Detailed FC flowcharts
        plantuml_flow = generate_detailed_fc_flowcharts(bc_name, fc_list)
        flow_filename = f"{bc_name}_flowcharts.puml"
        with open(flow_filename, 'w', encoding='utf-8') as f:
            f.write(plantuml_flow)
        print(f"✓ Detailed flowcharts: {flow_filename}")
        
        print("\n" + "=" * 70)
        print("SUCCESS! PlantUML files generated.")
        print("=" * 70)
        print(f"\nGenerated files:")
        print(f"  1. {arch_filename} - BC architecture and FC interactions")
        print(f"  2. {flow_filename} - Detailed FC flowcharts")
        print("\nYou can view these using:")
        print("  - PlantUML online: http://www.plantuml.com/plantuml/uml/")
        print("  - VS Code PlantUML extension")
        print("  - Local PlantUML installation")
        
    except ValueError as e:
        print(f"\n{e}")
        sys.exit(1)
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
