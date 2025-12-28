"""
SVG complexity analysis module.
Parses SVG files to count paths, nodes, and calculate complexity metrics.
"""

import re
import os
from typing import Dict, List, Tuple
from xml.etree import ElementTree as ET


def count_path_commands(d_attribute: str) -> Dict[str, int]:
    """
    Count SVG path commands in a 'd' attribute.
    
    Commands:
        M/m = moveto
        L/l = lineto
        H/h = horizontal lineto
        V/v = vertical lineto
        C/c = cubic bezier
        S/s = smooth cubic bezier
        Q/q = quadratic bezier
        T/t = smooth quadratic bezier
        A/a = arc
        Z/z = closepath
    
    Args:
        d_attribute: The 'd' attribute value from a path element
        
    Returns:
        Dictionary with command counts
    """
    commands = {
        'M': 0, 'L': 0, 'H': 0, 'V': 0,
        'C': 0, 'S': 0, 'Q': 0, 'T': 0,
        'A': 0, 'Z': 0
    }
    
    # Find all command letters (case-insensitive)
    found = re.findall(r'[MLHVCSQTAZmlhvcsqtaz]', d_attribute)
    
    for cmd in found:
        upper = cmd.upper()
        if upper in commands:
            commands[upper] += 1
    
    return commands


def calculate_node_count(d_attribute: str) -> int:
    """
    Estimate the number of nodes/control points in a path.
    
    Different commands contribute different node counts:
    - M, L, H, V: 1 point each
    - C: 3 points (2 control + 1 end)
    - S, Q: 2 points
    - T: 1 point
    - A: 1 point (endpoint)
    - Z: 0 points
    
    Args:
        d_attribute: The 'd' attribute value
        
    Returns:
        Estimated node count
    """
    commands = count_path_commands(d_attribute)
    
    nodes = 0
    nodes += commands['M'] * 1
    nodes += commands['L'] * 1
    nodes += commands['H'] * 1
    nodes += commands['V'] * 1
    nodes += commands['C'] * 3
    nodes += commands['S'] * 2
    nodes += commands['Q'] * 2
    nodes += commands['T'] * 1
    nodes += commands['A'] * 1
    # Z doesn't add nodes
    
    return nodes


def analyze_svg_file(svg_path: str) -> Dict:
    """
    Analyze an SVG file for complexity metrics.
    
    Args:
        svg_path: Path to SVG file
        
    Returns:
        Dictionary with analysis results
    """
    if not os.path.exists(svg_path):
        raise FileNotFoundError(f"SVG file not found: {svg_path}")
    
    # Get file size
    file_size_bytes = os.path.getsize(svg_path)
    file_size_kb = file_size_bytes / 1024
    
    # Parse SVG
    try:
        tree = ET.parse(svg_path)
        root = tree.getroot()
    except ET.ParseError as e:
        return {
            "error": f"Parse error: {e}",
            "file_size_kb": file_size_kb,
            "valid": False
        }
    
    # Remove namespace for easier parsing
    ns = {'svg': 'http://www.w3.org/2000/svg'}
    
    # Count elements
    path_count = 0
    total_nodes = 0
    total_commands = {'M': 0, 'L': 0, 'H': 0, 'V': 0, 'C': 0, 'S': 0, 'Q': 0, 'T': 0, 'A': 0, 'Z': 0}
    
    # Find all path elements (with or without namespace)
    paths = root.findall('.//{http://www.w3.org/2000/svg}path')
    if not paths:
        paths = root.findall('.//path')
    
    for path in paths:
        path_count += 1
        d = path.get('d', '')
        
        # Count commands
        cmds = count_path_commands(d)
        for key, val in cmds.items():
            total_commands[key] += val
        
        # Count nodes
        total_nodes += calculate_node_count(d)
    
    # Count other shape elements
    shape_elements = ['rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon']
    other_shapes = 0
    for shape in shape_elements:
        elements = root.findall(f'.//{{{ns.get("svg", "")}}}{shape}')
        if not elements:
            elements = root.findall(f'.//{shape}')
        other_shapes += len(elements)
    
    # Get viewBox and dimensions
    viewbox = root.get('viewBox', None)
    width = root.get('width', None)
    height = root.get('height', None)
    
    # Calculate complexity score (lower = better)
    # Weights: paths matter a lot, nodes matter too
    complexity_score = (
        path_count * 1.0 +
        total_nodes * 0.1 +
        total_commands['C'] * 0.05  # Cubic beziers are expensive
    )
    
    return {
        "valid": True,
        "file_size_kb": round(file_size_kb, 2),
        "path_count": path_count,
        "other_shapes": other_shapes,
        "total_nodes": total_nodes,
        "commands": total_commands,
        "viewbox": viewbox,
        "width": width,
        "height": height,
        "complexity_score": round(complexity_score, 2)
    }


def analyze_svg_string(svg_content: str) -> Dict:
    """
    Analyze SVG content from string.
    
    Args:
        svg_content: SVG content as string
        
    Returns:
        Dictionary with analysis results
    """
    file_size_bytes = len(svg_content.encode('utf-8'))
    file_size_kb = file_size_bytes / 1024
    
    try:
        root = ET.fromstring(svg_content)
    except ET.ParseError as e:
        return {
            "error": f"Parse error: {e}",
            "file_size_kb": file_size_kb,
            "valid": False
        }
    
    # Same analysis logic as file version
    path_count = 0
    total_nodes = 0
    total_commands = {'M': 0, 'L': 0, 'H': 0, 'V': 0, 'C': 0, 'S': 0, 'Q': 0, 'T': 0, 'A': 0, 'Z': 0}
    
    paths = root.findall('.//{http://www.w3.org/2000/svg}path')
    if not paths:
        paths = root.findall('.//path')
    
    for path in paths:
        path_count += 1
        d = path.get('d', '')
        
        cmds = count_path_commands(d)
        for key, val in cmds.items():
            total_commands[key] += val
        
        total_nodes += calculate_node_count(d)
    
    viewbox = root.get('viewBox', None)
    
    complexity_score = (
        path_count * 1.0 +
        total_nodes * 0.1 +
        total_commands['C'] * 0.05
    )
    
    return {
        "valid": True,
        "file_size_kb": round(file_size_kb, 2),
        "path_count": path_count,
        "total_nodes": total_nodes,
        "commands": total_commands,
        "viewbox": viewbox,
        "complexity_score": round(complexity_score, 2)
    }


class ComplexityLimits:
    """
    Configurable limits for SVG complexity.
    """
    
    # Stock-quality defaults
    MAX_PATHS = 200
    MAX_NODES = 5000
    MAX_FILE_SIZE_KB = 150
    MAX_COMPLEXITY_SCORE = 500
    
    @classmethod
    def check_limits(cls, analysis: Dict) -> Tuple[bool, List[str]]:
        """
        Check if SVG analysis passes complexity limits.
        
        Args:
            analysis: Result from analyze_svg_file or analyze_svg_string
            
        Returns:
            Tuple of (passed: bool, violations: list of strings)
        """
        if not analysis.get("valid", False):
            return False, [analysis.get("error", "Invalid SVG")]
        
        violations = []
        
        if analysis["path_count"] > cls.MAX_PATHS:
            violations.append(f"Too many paths: {analysis['path_count']} > {cls.MAX_PATHS}")
        
        if analysis["total_nodes"] > cls.MAX_NODES:
            violations.append(f"Too many nodes: {analysis['total_nodes']} > {cls.MAX_NODES}")
        
        if analysis["file_size_kb"] > cls.MAX_FILE_SIZE_KB:
            violations.append(f"File too large: {analysis['file_size_kb']}KB > {cls.MAX_FILE_SIZE_KB}KB")
        
        if analysis["complexity_score"] > cls.MAX_COMPLEXITY_SCORE:
            violations.append(f"Complexity too high: {analysis['complexity_score']} > {cls.MAX_COMPLEXITY_SCORE}")
        
        return len(violations) == 0, violations
