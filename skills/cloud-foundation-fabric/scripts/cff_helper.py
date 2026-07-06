#!/usr/bin/env python3
import os
import sys
import json
import shutil
import argparse
import subprocess
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parent.parent / "resources" / "cloud-foundation-fabric"
CFF_REPO_URL = "https://github.com/GoogleCloudPlatform/cloud-foundation-fabric.git"

def setup_repo(force_update=False):
    """Ensure the repository is cloned and optionally updated."""
    CACHE_DIR.parent.mkdir(parents=True, exist_ok=True)
    
    if not CACHE_DIR.exists():
        print(f"Cloning CFF repository from {CFF_REPO_URL} into {CACHE_DIR}...", file=sys.stderr)
        try:
            subprocess.run(
                ["git", "clone", "--depth", "1", CFF_REPO_URL, str(CACHE_DIR)],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            print("Successfully cloned CFF repository.", file=sys.stderr)
        except subprocess.CalledProcessError as e:
            print(f"Error cloning repository: {e.stderr.decode()}", file=sys.stderr)
            sys.exit(1)
    elif force_update:
        print("Updating CFF repository to the latest version...", file=sys.stderr)
        try:
            subprocess.run(
                ["git", "-C", str(CACHE_DIR), "pull", "origin", "master"],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            print("Successfully updated CFF repository.", file=sys.stderr)
        except subprocess.CalledProcessError:
            # Try main if master fails
            try:
                subprocess.run(
                    ["git", "-C", str(CACHE_DIR), "pull", "origin", "main"],
                    check=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                print("Successfully updated CFF repository.", file=sys.stderr)
            except subprocess.CalledProcessError as e:
                print(f"Error updating repository: {e.stderr.decode()}", file=sys.stderr)
                sys.exit(1)

def find_modules():
    """List all available modules under modules/."""
    modules_dir = CACHE_DIR / "modules"
    if not modules_dir.exists():
        return []
    
    modules = []
    for item in modules_dir.iterdir():
        if item.is_dir() and (item / "main.tf").exists():
            modules.append(item.name)
    return sorted(modules)

def get_module_path(module_name):
    """Get the absolute path of a module."""
    # Check if module exists directly under modules/
    path = CACHE_DIR / "modules" / module_name
    if path.exists() and path.is_dir():
        return path
    
    # Check if there are sub-modules
    for root, dirs, files in os.walk(str(CACHE_DIR / "modules")):
        if Path(root).name == module_name and "main.tf" in files:
            return Path(root)
            
    return None

def get_module_info(module_name):
    """Retrieve detailed information about a module (README, variables, etc.)."""
    module_path = get_module_path(module_name)
    if not module_path:
        return {"error": f"Module '{module_name}' not found."}
        
    readme_path = module_path / "README.md"
    readme_content = ""
    if readme_path.exists():
        with open(readme_path, "r", encoding="utf-8") as f:
            readme_content = f.read()
            
    variables = []
    variables_path = module_path / "variables.tf"
    if variables_path.exists():
        with open(variables_path, "r", encoding="utf-8") as f:
            variables = parse_tf_variables(f.read())
            
    outputs = []
    outputs_path = module_path / "outputs.tf"
    if outputs_path.exists():
        with open(outputs_path, "r", encoding="utf-8") as f:
            outputs = parse_tf_outputs(f.read())

    # Find examples in README or in separate examples folder
    examples = []
    examples_dir = module_path / "examples"
    if examples_dir.exists() and examples_dir.is_dir():
        for f_path in examples_dir.glob("*.tf"):
            try:
                with open(f_path, "r", encoding="utf-8") as f:
                    examples.append({
                        "name": f_path.name,
                        "content": f.read()
                    })
            except Exception:
                pass
                
    return {
        "name": module_name,
        "path": str(module_path.relative_to(CACHE_DIR)),
        "readme_summary": extract_readme_summary(readme_content),
        "variables": variables,
        "outputs": outputs,
        "examples": examples
    }

def extract_readme_summary(readme_content):
    """Extract a summary/description from the module README."""
    if not readme_content:
        return "No README available."
    
    lines = readme_content.split("\n")
    summary_lines = []
    capture = False
    
    # Just capture the first few paragraphs up to the first major heading/table
    for line in lines:
        if line.startswith("#"):
            if not summary_lines:
                capture = True
                continue
            else:
                break
        if line.startswith("##") or line.strip().startswith("|") or "<!--" in line:
            break
        if capture:
            summary_lines.append(line)
            
    return "\n".join(summary_lines).strip()

def parse_tf_variables(content):
    """Simple parser to extract variable names, types, descriptions, and defaults."""
    variables = []
    import re
    # Match variable blocks
    matches = re.finditer(r'variable\s+"([^"]+)"\s*\{([^}]+)\}', content)
    for m in matches:
        var_name = m.group(1)
        block = m.group(2)
        
        var_type = "any"
        type_match = re.search(r'type\s*=\s*(.+)', block)
        if type_match:
            var_type = type_match.group(1).strip()
            
        description = ""
        desc_match = re.search(r'description\s*=\s*"([^"]+)"', block)
        if desc_match:
            description = desc_match.group(1)
            
        default = "Required"
        default_match = re.search(r'default\s*=\s*(.+)', block)
        if default_match:
            default = default_match.group(1).strip()
            
        variables.append({
            "name": var_name,
            "type": var_type,
            "description": description,
            "default": default
        })
    return variables

def parse_tf_outputs(content):
    """Simple parser to extract output names and descriptions."""
    outputs = []
    import re
    matches = re.finditer(r'output\s+"([^"]+)"\s*\{([^}]+)\}', content)
    for m in matches:
        out_name = m.group(1)
        block = m.group(2)
        
        description = ""
        desc_match = re.search(r'description\s*=\s*"([^"]+)"', block)
        if desc_match:
            description = desc_match.group(1)
            
        outputs.append({
            "name": out_name,
            "description": description
        })
    return outputs

def search_cff(query):
    """Search modules, variables, and readme files for matching query."""
    results = []
    query_lower = query.lower()
    
    # Search module directories
    modules_dir = CACHE_DIR / "modules"
    if not modules_dir.exists():
        return results
        
    for item in modules_dir.iterdir():
        if item.is_dir() and (item / "main.tf").exists():
            mod_name = item.name
            score = 0
            match_reasons = []
            
            if query_lower in mod_name.lower():
                score += 50
                match_reasons.append("Module name match")
                
            readme_path = item / "README.md"
            if readme_path.exists():
                with open(readme_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                    if query_lower in content.lower():
                        score += 20
                        match_reasons.append("README match")
                        
            if score > 0:
                results.append({
                    "module": mod_name,
                    "score": score,
                    "reasons": match_reasons,
                    "path": str(item.relative_to(CACHE_DIR))
                })
                
    return sorted(results, key=lambda x: x["score"], reverse=True)

def generate_module_boilerplate(module_name):
    """Generate a boilerplate Terraform config calling this module."""
    info = get_module_info(module_name)
    if "error" in info:
        return info["error"]
        
    boilerplate = []
    boilerplate.append(f'module "{module_name}" {{')
    boilerplate.append(f'  source = "github.com/GoogleCloudPlatform/cloud-foundation-fabric//modules/{module_name}?ref=vX.Y.Z" # Replace with latest tag if desired')
    boilerplate.append('')
    
    # Separate required and optional variables
    required_vars = []
    optional_vars = []
    
    for var in info["variables"]:
        if var["default"] == "Required":
            required_vars.append(var)
        else:
            optional_vars.append(var)
            
    boilerplate.append("  # Required Variables")
    for var in required_vars:
        desc = f" # {var['description']}" if var["description"] else ""
        boilerplate.append(f'  {var["name"]:30} = null{desc}')
        
    if optional_vars:
        boilerplate.append('')
        boilerplate.append("  # Optional Variables (Commonly used defaults shown)")
        for var in optional_vars[:10]: # Limit to top 10 optional for readability
            desc = f" # {var['description']}" if var["description"] else ""
            boilerplate.append(f'  # {var["name"]:28} = {var["default"]}{desc}')
            
    boilerplate.append("}")
    return "\n".join(boilerplate)

def main():
    parser = argparse.ArgumentParser(description="Google Cloud Foundation Fabric Helper Tool")
    subparsers = parser.add_subparsers(dest="command", help="Subcommand to run")
    
    # Update command
    subparsers.add_parser("update", help="Update CFF cache to the latest main/master branch")
    
    # List command
    subparsers.add_parser("list", help="List all available CFF modules")
    
    # Search command
    search_parser = subparsers.add_parser("search", help="Search CFF modules and resources")
    search_parser.add_argument("query", help="Term to search for")
    
    # Info command
    info_parser = subparsers.add_parser("info", help="Get detailed info about a module")
    info_parser.add_argument("module", help="Name of the module")
    
    # Example command
    ex_parser = subparsers.add_parser("example", help="Get examples for a module")
    ex_parser.add_argument("module", help="Name of the module")
    
    # Generate command
    gen_parser = subparsers.add_parser("generate", help="Generate Terraform boilerplate for a module")
    gen_parser.add_argument("module", help="Name of the module")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
        
    # Always ensure repo setup unless running update explicitly
    setup_repo(force_update=(args.command == "update"))
    
    if args.command == "update":
        # Handled by setup_repo above
        pass
    elif args.command == "list":
        mods = find_modules()
        print("\nAvailable CFF Modules:")
        for m in mods:
            print(f" - {m}")
    elif args.command == "search":
        results = search_cff(args.query)
        if not results:
            print(f"No modules found matching '{args.query}'.")
        else:
            print(f"Search results for '{args.query}':")
            for r in results[:10]:
                print(f" - {r['module']} (score: {r['score']}, matches: {', '.join(r['reasons'])})")
    elif args.command == "info":
        info = get_module_info(args.module)
        if "error" in info:
            print(info["error"])
            sys.exit(1)
        print(f"Module: {info['name']}")
        print(f"Path: {info['path']}")
        print(f"\nDescription:\n{info['readme_summary']}")
        print(f"\nVariables ({len(info['variables'])}):")
        for v in info["variables"][:15]:
            req_str = "Required" if v["default"] == "Required" else f"Default: {v['default']}"
            print(f"  * {v['name']} ({v['type']}) - {req_str}")
            if v["description"]:
                print(f"    Description: {v['description']}")
        if len(info["variables"]) > 15:
            print(f"  ... and {len(info['variables']) - 15} more variables.")
    elif args.command == "example":
        info = get_module_info(args.module)
        if "error" in info:
            print(info["error"])
            sys.exit(1)
        if not info["examples"]:
            print(f"No built-in examples found for '{args.module}'. Check variables or README for details.")
        else:
            for ex in info["examples"]:
                print(f"--- Example: {ex['name']} ---")
                print(ex["content"])
                print("-" * 40)
    elif args.command == "generate":
        boilerplate = generate_module_boilerplate(args.module)
        print(boilerplate)

if __name__ == "__main__":
    main()
