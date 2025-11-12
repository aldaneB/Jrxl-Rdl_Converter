#!/usr/bin/env python3
"""
JRXML to RDL Converter
Converts JasperReports JRXML files to SQL Server Reporting Services RDL files.

This script handles the conversion of:
- Report structure and layout
- Parameters and fields
- Data sources and queries
- Text elements and formatting
- Styles and positioning
- Page settings

Usage:
    python jrxml_to_rdl_converter.py <input.jrxml> [output.rdl]
"""

import xml.etree.ElementTree as ET
import re
import uuid
import argparse
import sys
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from pathlib import Path


class JRXMLToRDLConverter:
    """Main converter class for transforming JRXML to RDL format."""
    
    def __init__(self):
        self.namespaces = {
            'jr': 'http://jasperreports.sourceforge.net/jasperreports',
            'rd': 'http://schemas.microsoft.com/SQLServer/reporting/reportdesigner',
            'df': 'http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition/defaultfontfamily',
            'am': 'http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition/authoringmetadata'
        }
        
        # JRXML namespace for finding elements
        self.jrxml_namespace = 'http://jasperreports.sourceforge.net/jasperreports'
        
        # Element mapping from JRXML to RDL
        self.element_mapping = {
            'textField': 'Textbox',
            'staticText': 'Textbox',
            'image': 'Image',
            'line': 'Line',
            'rectangle': 'Rectangle',
            'ellipse': 'Rectangle',  # Approximate with rectangle
            'subreport': 'Subreport'
        }
        
        # Style mapping
        self.style_mapping = {
            'fontName': 'FontFamily',
            'fontSize': 'FontSize',
            'isBold': 'FontWeight',
            'isItalic': 'FontStyle',
            'isUnderline': 'TextDecoration',
            'forecolor': 'Color',
            'backcolor': 'BackgroundColor'
        }
        
        # Data type mapping
        self.type_mapping = {
            'java.lang.String': 'String',
            'java.lang.Integer': 'Integer',
            'java.lang.Long': 'Integer',
            'java.lang.Double': 'Float',
            'java.lang.Float': 'Float',
            'java.lang.Boolean': 'Boolean',
            'java.sql.Date': 'DateTime',
            'java.sql.Timestamp': 'DateTime',
            'java.util.Date': 'DateTime',
            'java.math.BigDecimal': 'Float'
        }

    def convert(self, jrxml_file_path: str, output_path: str = None) -> str:
        """
        Convert JRXML file to RDL format.
        
        Args:
            jrxml_file_path: Path to the input JRXML file
            output_path: Path for the output RDL file (optional)
            
        Returns:
            Path to the generated RDL file
        """
        try:
            # Parse the JRXML file
            tree = ET.parse(jrxml_file_path)
            root = tree.getroot()
            
            # Create RDL root element
            rdl_root = self._create_rdl_root()
            
            # Convert report metadata
            self._convert_report_metadata(root, rdl_root)
            
            # Convert data sources
            self._convert_data_sources(root, rdl_root)
            
            # Convert parameters
            self._convert_parameters(root, rdl_root)
            
            # Convert fields
            self._convert_fields(root, rdl_root)
            
            # Convert report body
            self._convert_report_body(root, rdl_root)
            
            # Convert page settings
            self._convert_page_settings(root, rdl_root)
            
            # Sanitize parameter panel layout to avoid SSRS mismatch errors
            self._remove_parameter_layout(rdl_root)
            
            # Generate output filename if not provided
            if not output_path:
                base_name = str(Path(jrxml_file_path).stem)
                output_path = str(Path(jrxml_file_path).parent / f"{base_name}_converted.rdl")
            
            # Write the RDL file
            self._write_rdl_file(rdl_root, output_path)
            
            print(f"Successfully converted {jrxml_file_path} to {output_path}")
            return output_path
            
        except Exception as e:
            print(f"Error converting file: {str(e)}", file=sys.stderr)
            raise

    def _remove_parameter_layout(self, rdl_root: ET.Element) -> None:
        """Remove ReportParametersLayout and related elements so SSRS auto-generates a valid panel."""
        # Remove ALL ReportParametersLayout elements (including nested ones)
        layouts = rdl_root.findall('.//ReportParametersLayout')
        for layout in layouts:
            parent = layout.getparent() if hasattr(layout, 'getparent') else None
            if parent is not None:
                parent.remove(layout)
            else:
                rdl_root.remove(layout)
        
        # Also remove any rd:ReportParametersLayout elements using full namespace
        rd_layouts = rdl_root.findall('.//{http://schemas.microsoft.com/SQLServer/reporting/reportdesigner}ReportParametersLayout')
        for rd_layout in rd_layouts:
            parent = rd_layout.getparent() if hasattr(rd_layout, 'getparent') else None
            if parent is not None:
                parent.remove(rd_layout)
            else:
                rdl_root.remove(rd_layout)
        
        # Remove hidden parameters to avoid parameter panel issues
        report_params = rdl_root.find('ReportParameters')
        if report_params is not None:
            params_to_remove = []
            for param in report_params.findall('ReportParameter'):
                hidden = param.find('Hidden')
                if hidden is not None and hidden.text == 'true':
                    param_name = param.get('Name', 'Unknown')
                    params_to_remove.append(param)
            
            for param in params_to_remove:
                report_params.remove(param)
            
            # If no parameters left, remove the entire ReportParameters section
            remaining_params = report_params.findall('ReportParameter')
            if not remaining_params:
                rdl_root.remove(report_params)

    def _create_rdl_root(self) -> ET.Element:
        """Create the root RDL element with proper namespaces."""
        rdl_root = ET.Element('Report')
        rdl_root.set('MustUnderstand', 'df')
        rdl_root.set('xmlns', 'http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition')
        rdl_root.set('xmlns:rd', 'http://schemas.microsoft.com/SQLServer/reporting/reportdesigner')
        rdl_root.set('xmlns:df', 'http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition/defaultfontfamily')
        rdl_root.set('xmlns:am', 'http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition/authoringmetadata')
        
        # Add report unit type
        unit_type = ET.SubElement(rdl_root, 'rd:ReportUnitType')
        unit_type.text = 'Mm'
        
        # Add report ID
        report_id = ET.SubElement(rdl_root, 'rd:ReportID')
        report_id.text = str(uuid.uuid4())
        
        # Add authoring metadata
        self._add_authoring_metadata(rdl_root)
        
        # Add default font family
        default_font = ET.SubElement(rdl_root, 'df:DefaultFontFamily')
        default_font.text = 'Segoe UI'
        
        # Add auto refresh
        auto_refresh = ET.SubElement(rdl_root, 'AutoRefresh')
        auto_refresh.text = '0'
        
        return rdl_root

    def _add_authoring_metadata(self, root: ET.Element):
        """Add authoring metadata to the RDL."""
        am_metadata = ET.SubElement(root, 'am:AuthoringMetadata')
        
        # Created by
        created_by = ET.SubElement(am_metadata, 'am:CreatedBy')
        name = ET.SubElement(created_by, 'am:Name')
        name.text = 'JRXML Converter'
        version = ET.SubElement(created_by, 'am:Version')
        version.text = '1.0.0.0'
        
        # Updated by
        updated_by = ET.SubElement(am_metadata, 'am:UpdatedBy')
        name = ET.SubElement(updated_by, 'am:Name')
        name.text = 'JRXML Converter'
        version = ET.SubElement(updated_by, 'am:Version')
        version.text = '1.0.0.0'
        
        # Last modified timestamp
        timestamp = ET.SubElement(am_metadata, 'am:LastModifiedTimestamp')
        timestamp.text = datetime.now().isoformat() + 'Z'

    def _convert_report_metadata(self, jrxml_root: ET.Element, rdl_root: ET.Element):
        """Convert basic report metadata."""
        # Extract report name
        report_name = jrxml_root.get('name', 'ConvertedReport')
        
        # Force Letter page size (8.5in x 11in)
        page_width = 215.9  # mm
        page_height = 279.4  # mm
        
        # Store for later use in page settings
        self.page_width = page_width
        self.page_height = page_height
        self.report_name = report_name

    def _convert_data_sources(self, jrxml_root: ET.Element, rdl_root: ET.Element):
        """Convert data sources from JRXML to RDL format."""
        data_sources = ET.SubElement(rdl_root, 'DataSources')
        
        # Create a default data source (JRXML doesn't have explicit data sources like RDL)
        data_source = ET.SubElement(data_sources, 'DataSource')
        data_source.set('Name', 'DefaultDataSource')
        
        # Security type
        security_type = ET.SubElement(data_source, 'rd:SecurityType')
        security_type.text = 'Integrated'
        
        # Connection properties
        conn_props = ET.SubElement(data_source, 'ConnectionProperties')
        
        data_provider = ET.SubElement(conn_props, 'DataProvider')
        data_provider.text = 'SQL'
        
        connect_string = ET.SubElement(conn_props, 'ConnectString')
        connect_string.text = 'Data Source=localhost;Initial Catalog=YourDatabase'
        
        integrated_security = ET.SubElement(conn_props, 'IntegratedSecurity')
        integrated_security.text = 'true'
        
        # Data source ID
        ds_id = ET.SubElement(data_source, 'rd:DataSourceID')
        ds_id.text = str(uuid.uuid4())

    def _convert_parameters(self, jrxml_root: ET.Element, rdl_root: ET.Element):
        """Convert parameters from JRXML to RDL format."""
        # Find all parameter elements in JRXML
        param_elements = jrxml_root.findall(f'.//{{{self.jrxml_namespace}}}parameter')
        
        # Only create ReportParameters element if there are parameters
        if param_elements:
            parameters = ET.SubElement(rdl_root, 'ReportParameters')
            
            for param in param_elements:
                param_name = param.get('name')
                param_class = param.get('class', 'java.lang.String')
                is_for_prompting = param.get('isForPrompting', 'true')
                
                if param_name:
                    rdl_param = ET.SubElement(parameters, 'ReportParameter')
                    rdl_param.set('Name', param_name)
                    
                    # Data type
                    data_type = ET.SubElement(rdl_param, 'DataType')
                    data_type.text = self.type_mapping.get(param_class, 'String')
                    
                    # Default value
                    default_expr = param.find(f'{{{self.jrxml_namespace}}}defaultValueExpression')
                    if default_expr is not None and default_expr.text:
                        default_value = ET.SubElement(rdl_param, 'DefaultValue')
                        values = ET.SubElement(default_value, 'Values')
                        value = ET.SubElement(values, 'Value')
                        # Clean up CDATA wrapper if present
                        default_text = default_expr.text.strip()
                        if default_text.startswith('<![CDATA[') and default_text.endswith(']]>'):
                            default_text = default_text[9:-3].strip()
                        value.text = default_text
                    
                    # Prompt - only add if parameter is for prompting
                    if is_for_prompting.lower() == 'true':
                        prompt = ET.SubElement(rdl_param, 'Prompt')
                        prompt.text = param_name.replace('_', ' ').title()
                    
                    # Hidden parameter
                    hidden = ET.SubElement(rdl_param, 'Hidden')
                    hidden.text = 'false' if is_for_prompting.lower() == 'true' else 'true'

    def _convert_fields(self, jrxml_root: ET.Element, rdl_root: ET.Element):
        """Convert fields from JRXML to RDL format."""
        # Fields in RDL are typically defined within datasets
        # We'll create a default dataset for the fields
        datasets = ET.SubElement(rdl_root, 'DataSets')
        dataset = ET.SubElement(datasets, 'DataSet')
        dataset.set('Name', 'MainDataSet')
        
        # Query
        query = ET.SubElement(dataset, 'Query')
        query_string = ET.SubElement(query, 'DataSourceName')
        query_string.text = 'DefaultDataSource'
        
        command_text = ET.SubElement(query, 'CommandText')
        # Try to extract query from JRXML
        query_elem = jrxml_root.find(f'{{{self.jrxml_namespace}}}queryString')
        if query_elem is not None and query_elem.text:
            query_text = query_elem.text.strip()
            # Clean up CDATA wrapper if present
            if query_text.startswith('<![CDATA[') and query_text.endswith(']]>'):
                query_text = query_text[9:-3].strip()
            command_text.text = query_text
        else:
            command_text.text = 'SELECT * FROM YourTable'
        
        # Find all field elements in JRXML
        field_elements = jrxml_root.findall(f'.//{{{self.jrxml_namespace}}}field')
        
        # Only create Fields element if there are fields
        if field_elements:
            fields = ET.SubElement(dataset, 'Fields')
            
            for field in field_elements:
                field_name = field.get('name')
                field_class = field.get('class', 'java.lang.String')
                
                if field_name:
                    rdl_field = ET.SubElement(fields, 'Field')
                    rdl_field.set('Name', field_name)
                    
                    data_field = ET.SubElement(rdl_field, 'DataField')
                    data_field.text = field_name
                    
                    # Type
                    field_type = ET.SubElement(rdl_field, 'rd:TypeName')
                    field_type.text = self.type_mapping.get(field_class, 'String')
                    
                    # Field description if present
                    field_desc = field.find(f'{{{self.jrxml_namespace}}}fieldDescription')
                    if field_desc is not None and field_desc.text:
                        # Clean up CDATA wrapper if present
                        desc_text = field_desc.text.strip()
                        if desc_text.startswith('<![CDATA[') and desc_text.endswith(']]>'):
                            desc_text = desc_text[9:-3].strip()
                        if desc_text:  # Only add if there's actual content
                            field_description = ET.SubElement(rdl_field, 'rd:FieldDescription')
                            field_description.text = desc_text

    def _convert_report_body(self, jrxml_root: ET.Element, rdl_root: ET.Element):
        """Convert the main report body from JRXML to RDL format."""
        report_sections = ET.SubElement(rdl_root, 'ReportSections')
        report_section = ET.SubElement(report_sections, 'ReportSection')
        
        # Add required Width element to ReportSection
        section_width = ET.SubElement(report_section, 'Width')
        section_width.text = f"{self.page_width}mm"
        
        body = ET.SubElement(report_section, 'Body')
        
        # Set body dimensions
        body_height = ET.SubElement(body, 'Height')
        body_height.text = f"{self.page_height - 40}mm"  # Account for margins
        
        body_style = ET.SubElement(body, 'Style')
        border = ET.SubElement(body_style, 'Border')
        border_style = ET.SubElement(border, 'Style')
        border_style.text = 'None'
        
        # Collect all bands with namespace
        jr = self.jrxml_namespace
        all_bands: List[ET.Element] = []
        
        # Background bands
        background_bands = jrxml_root.findall(f'.//{{{jr}}}background/{{{jr}}}band')
        all_bands.extend(background_bands)
        
        # Detail bands
        detail_bands = jrxml_root.findall(f'.//{{{jr}}}detail/{{{jr}}}band')
        all_bands.extend(detail_bands)
        
        # Other common bands
        for band_type in ['title', 'pageHeader', 'columnHeader', 'pageFooter', 'columnFooter', 'summary']:
            bands = jrxml_root.findall(f'.//{{{jr}}}{band_type}/{{{jr}}}band')
            all_bands.extend(bands)
        
        if not all_bands:
            return
        
        report_items = ET.SubElement(body, 'ReportItems')
        
        # Pagination attributes
        body_height_mm = float((self.page_height - 40))
        current_top_mm: float = 0.0
        page_accumulator_mm: float = 0.0
        previous_rectangle: Optional[ET.Element] = None
        
        for band in all_bands:
            # Compute band height in mm
            band_height_attr = band.get('height', '20')
            band_height_mm = self._convert_units(band_height_attr)
            
            # If adding this band exceeds the page body height, add a page break to previous rectangle
            if previous_rectangle is not None and page_accumulator_mm + band_height_mm > body_height_mm:
                page_break = ET.SubElement(previous_rectangle, 'PageBreak')
                break_location = ET.SubElement(page_break, 'BreakLocation')
                break_location.text = 'End'
                page_accumulator_mm = 0.0
            
            # Create a rectangle container for this band
            rectangle = ET.SubElement(report_items, 'Rectangle')
            rect_name = band.get('uuid') or f"band_{id(band)}"
            rectangle.set('Name', rect_name)
            
            # Rectangle positioning and size
            rect_top = ET.SubElement(rectangle, 'Top')
            rect_top.text = f"{round(current_top_mm, 2)}mm"
            rect_left = ET.SubElement(rectangle, 'Left')
            rect_left.text = '0mm'
            rect_height = ET.SubElement(rectangle, 'Height')
            rect_height.text = f"{band_height_mm}mm"
            rect_width = ET.SubElement(rectangle, 'Width')
            rect_width.text = f"{self.page_width}mm"
            
            # Rectangle style (single Style block)
            rect_style = ET.SubElement(rectangle, 'Style')
            rect_border = ET.SubElement(rect_style, 'Border')
            rect_border_style = ET.SubElement(rect_border, 'Style')
            rect_border_style.text = 'None'
            
            # Add child items inside the rectangle
            rect_items = ET.SubElement(rectangle, 'ReportItems')
            
            # Convert elements within the band into the rectangle's ReportItems
            for element in band:
                # Namespace-agnostic tag name
                element_tag = element.tag
                if element_tag.startswith('{'):
                    element_tag = element_tag.split('}')[1]
                if element_tag in self.element_mapping:
                    rdl_element = self._convert_element(element)
                    if rdl_element is not None:
                        rect_items.append(rdl_element)
            
            # Update accumulators
            current_top_mm = round(current_top_mm + band_height_mm, 2)
            page_accumulator_mm += band_height_mm
            previous_rectangle = rectangle
        
        # Page configuration
        page = ET.SubElement(report_section, 'Page')
        
        # Page header
        page_header = ET.SubElement(page, 'PageHeader')
        page_header_height = ET.SubElement(page_header, 'Height')
        page_header_height.text = '10mm'
        
        # Page footer
        page_footer = ET.SubElement(page, 'PageFooter')
        page_footer_height = ET.SubElement(page_footer, 'Height')
        page_footer_height.text = '10mm'
        
        # Page dimensions
        page_height = ET.SubElement(page, 'PageHeight')
        page_height.text = f"{self.page_height}mm"
        page_width = ET.SubElement(page, 'PageWidth')
        page_width.text = f"{self.page_width}mm"
        
        # Margins
        left_margin = ET.SubElement(page, 'LeftMargin')
        left_margin.text = f"{self._convert_units(jrxml_root.get('leftMargin', '20'))}mm"
        right_margin = ET.SubElement(page, 'RightMargin')
        right_margin.text = f"{self._convert_units(jrxml_root.get('rightMargin', '20'))}mm"
        top_margin = ET.SubElement(page, 'TopMargin')
        top_margin.text = f"{self._convert_units(jrxml_root.get('topMargin', '20'))}mm"
        bottom_margin = ET.SubElement(page, 'BottomMargin')
        bottom_margin.text = f"{self._convert_units(jrxml_root.get('bottomMargin', '20'))}mm"
        
        # Column spacing and style
        column_spacing = ET.SubElement(page, 'ColumnSpacing')
        column_spacing.text = '0.13cm'
        page_style = ET.SubElement(page, 'Style')

    def _convert_element(self, element: ET.Element) -> Optional[ET.Element]:
        """Convert a single JRXML element to RDL format."""
        # Handle namespace in element tag
        element_tag = element.tag
        if element_tag.startswith('{'):
            element_tag = element_tag.split('}')[1]
        
        element_type = self.element_mapping.get(element_tag)
        if not element_type:
            return None
        
        # Create the RDL element
        rdl_element = ET.Element(element_type)
        
        # Set name - RDL requires a Name attribute for all report items
        name = element.get('name') or element.get('uuid')
        if not name:
            # Generate a unique name if none exists
            name = f"{element_tag}_{id(element)}"
        rdl_element.set('Name', name)
        
        # Convert positioning
        self._convert_positioning(element, rdl_element)
        
        # Convert styling
        self._convert_styling(element, rdl_element)
        
        # Convert content based on element type
        if element_type == 'Textbox':
            self._convert_textbox_content(element, rdl_element)
        elif element_type == 'Image':
            self._convert_image_content(element, rdl_element)
        elif element_type == 'Line':
            self._convert_line_content(element, rdl_element)
        elif element_type == 'Rectangle':
            self._convert_rectangle_content(element, rdl_element)
        elif element_type == 'Subreport':
            self._convert_subreport_content(element, rdl_element)
        
        return rdl_element

    def _convert_positioning(self, jrxml_element: ET.Element, rdl_element: ET.Element):
        """Convert positioning attributes from JRXML to RDL."""
        # Get reportElement if it exists (common in JRXML)
        report_element = jrxml_element.find(f'{{{self.jrxml_namespace}}}reportElement')
        if report_element is None:
            report_element = jrxml_element
        
        # Top position
        top = report_element.get('y', '0')
        rdl_top = ET.SubElement(rdl_element, 'Top')
        rdl_top.text = f"{self._convert_units(top)}mm"
        
        # Left position
        left = report_element.get('x', '0')
        rdl_left = ET.SubElement(rdl_element, 'Left')
        rdl_left.text = f"{self._convert_units(left)}mm"
        
        # Height
        height = report_element.get('height', '20')
        rdl_height = ET.SubElement(rdl_element, 'Height')
        rdl_height.text = f"{self._convert_units(height)}mm"
        
        # Width
        width = report_element.get('width', '100')
        rdl_width = ET.SubElement(rdl_element, 'Width')
        rdl_width.text = f"{self._convert_units(width)}mm"

    def _convert_styling(self, jrxml_element: ET.Element, rdl_element: ET.Element):
        """Convert styling from JRXML to RDL format."""
        style = ET.SubElement(rdl_element, 'Style')
        
        # Get reportElement if it exists (common in JRXML)
        report_element = jrxml_element.find(f'{{{self.jrxml_namespace}}}reportElement')
        if report_element is None:
            report_element = jrxml_element
        
        # Get textElement for font styling
        text_element = jrxml_element.find(f'{{{self.jrxml_namespace}}}textElement')
        font_element = None
        if text_element is not None:
            font_element = text_element.find(f'{{{self.jrxml_namespace}}}font')
        
        # Font family
        font_name = None
        if font_element is not None:
            font_name = font_element.get('fontName')
        if not font_name:
            font_name = report_element.get('fontName')
        if font_name:
            font_family = ET.SubElement(style, 'FontFamily')
            font_family.text = font_name
        
        # Font size
        font_size = None
        if font_element is not None:
            font_size = font_element.get('size')
        if not font_size:
            font_size = report_element.get('fontSize')
        if font_size:
            rdl_font_size = ET.SubElement(style, 'FontSize')
            rdl_font_size.text = f"{font_size}pt"
        
        # Font weight
        is_bold = None
        if font_element is not None:
            is_bold = font_element.get('isBold')
        if not is_bold:
            is_bold = report_element.get('isBold')
        if is_bold == 'true':
            font_weight = ET.SubElement(style, 'FontWeight')
            font_weight.text = 'Bold'
        
        # Font style
        is_italic = None
        if font_element is not None:
            is_italic = font_element.get('isItalic')
        if not is_italic:
            is_italic = report_element.get('isItalic')
        if is_italic == 'true':
            font_style = ET.SubElement(style, 'FontStyle')
            font_style.text = 'Italic'
        
        # Text decoration
        is_underline = None
        if font_element is not None:
            is_underline = font_element.get('isUnderline')
        if not is_underline:
            is_underline = report_element.get('isUnderline')
        if is_underline == 'true':
            text_decoration = ET.SubElement(style, 'TextDecoration')
            text_decoration.text = 'Underline'
        
        # Colors
        forecolor = report_element.get('forecolor')
        if forecolor:
            color = ET.SubElement(style, 'Color')
            # Add # prefix only if not already present
            if forecolor.startswith('#'):
                color.text = forecolor
            else:
                color.text = f"#{forecolor}"
        
        backcolor = report_element.get('backcolor')
        if backcolor:
            background_color = ET.SubElement(style, 'BackgroundColor')
            # Add # prefix only if not already present
            if backcolor.startswith('#'):
                background_color.text = backcolor
            else:
                background_color.text = f"#{backcolor}"
        
        # Border
        border = ET.SubElement(style, 'Border')
        border_style = ET.SubElement(border, 'Style')
        border_style.text = 'None'

    def _convert_textbox_content(self, jrxml_element: ET.Element, rdl_element: ET.Element):
        """Convert textbox content from JRXML to RDL."""
        # Can grow
        report_element = jrxml_element.find(f'{{{self.jrxml_namespace}}}reportElement')
        if report_element is not None:
            can_grow = report_element.get('isStretchWithOverflow', 'false')
            rdl_can_grow = ET.SubElement(rdl_element, 'CanGrow')
            rdl_can_grow.text = can_grow.lower()
            
            # Keep together
            keep_together = report_element.get('isBlankWhenNull', 'false')
            rdl_keep_together = ET.SubElement(rdl_element, 'KeepTogether')
            rdl_keep_together.text = keep_together.lower()
        
        # Paragraphs
        paragraphs = ET.SubElement(rdl_element, 'Paragraphs')
        paragraph = ET.SubElement(paragraphs, 'Paragraph')
        
        # Text runs
        text_runs = ET.SubElement(paragraph, 'TextRuns')
        text_run = ET.SubElement(text_runs, 'TextRun')
        
        # Value
        value = ET.SubElement(text_run, 'Value')
        
        # Check if it's a text field or static text (handle namespace)
        element_tag = jrxml_element.tag
        if element_tag.startswith('{'):
            element_tag = element_tag.split('}')[1]
        
        if element_tag == 'textField':
            # Get the expression
            text_field_expr = jrxml_element.find(f'{{{self.jrxml_namespace}}}textFieldExpression')
            if text_field_expr is not None and text_field_expr.text:
                # Convert JRXML expression to RDL expression
                expr_text = self._convert_expression(text_field_expr.text.strip())
                value.text = expr_text
            else:
                value.text = '=Fields!FieldName.Value'
        else:  # staticText
            text_elem = jrxml_element.find(f'{{{self.jrxml_namespace}}}text')
            if text_elem is not None and text_elem.text:
                text_content = text_elem.text.strip()
                # Clean up CDATA wrapper if present
                if text_content.startswith('<![CDATA[') and text_content.endswith(']]>'):
                    text_content = text_content[9:-3].strip()
                value.text = text_content
            else:
                value.text = 'Static Text'
        
        # Style for text run
        text_style = ET.SubElement(text_run, 'Style')
        
        # Paragraph style
        para_style = ET.SubElement(paragraph, 'Style')

    def _convert_image_content(self, jrxml_element: ET.Element, rdl_element: ET.Element):
        """Convert image content from JRXML to RDL."""
        # Source
        source = ET.SubElement(rdl_element, 'Source')
        source.text = 'External'
        
        # Value
        value = ET.SubElement(rdl_element, 'Value')
        value.text = 'http://example.com/image.jpg'  # Default placeholder
        
        # Sizing
        sizing = ET.SubElement(rdl_element, 'Sizing')
        sizing.text = 'FitProportional'

    def _convert_line_content(self, jrxml_element: ET.Element, rdl_element: ET.Element):
        """Convert line content from JRXML to RDL."""
        # Line style
        line_style = ET.SubElement(rdl_element, 'LineStyle')
        line_style.text = 'Solid'
        
        # Line width
        line_width = ET.SubElement(rdl_element, 'LineWidth')
        line_width.text = '1pt'

    def _convert_rectangle_content(self, jrxml_element: ET.Element, rdl_element: ET.Element):
        """Convert rectangle content from JRXML to RDL."""
        # Rectangle-specific content (no additional styling needed as it's handled by _convert_styling)
        pass
    
    def _convert_subreport_content(self, jrxml_element: ET.Element, rdl_element: ET.Element):
        """Convert subreport content from JRXML to RDL."""
        # Get subreport expression (the path to the subreport file)
        subreport_expr = jrxml_element.find(f'{{{self.jrxml_namespace}}}subreportExpression')
        if subreport_expr is not None and subreport_expr.text:
            # Extract the report path from the expression
            expr_text = subreport_expr.text.strip()
            # Clean up CDATA wrapper if present
            if expr_text.startswith('<![CDATA[') and expr_text.endswith(']]>'):
                expr_text = expr_text[9:-3].strip()
            
            # Convert JRXML expression to RDL expression
            # Handle path concatenation: $P{SUBREPORT_DIR} + "filename.jasper"
            # Convert to RDL: =Parameters!SUBREPORT_DIR.Value & "filename.rdl"
            rdl_expr = self._convert_expression(expr_text)
            
            # Replace .jasper with .rdl in the expression
            rdl_expr = rdl_expr.replace('.jasper', '.rdl')
            rdl_expr = rdl_expr.replace('.jasper"', '.rdl"')
            
            # Set ReportName (RDL uses ReportName for the report path/name)
            report_name = ET.SubElement(rdl_element, 'ReportName')
            report_name.text = rdl_expr
        
        # Convert subreport parameters
        subreport_params = jrxml_element.findall(f'{{{self.jrxml_namespace}}}subreportParameter')
        if subreport_params:
            parameters = ET.SubElement(rdl_element, 'Parameters')
            
            for param in subreport_params:
                param_name = param.get('name')
                if param_name:
                    param_elem = ET.SubElement(parameters, 'Parameter')
                    param_elem.set('Name', param_name)
                    
                    # Get parameter value expression
                    param_expr = param.find(f'{{{self.jrxml_namespace}}}subreportParameterExpression')
                    if param_expr is not None and param_expr.text:
                        expr_text = param_expr.text.strip()
                        # Clean up CDATA wrapper if present
                        if expr_text.startswith('<![CDATA[') and expr_text.endswith(']]>'):
                            expr_text = expr_text[9:-3].strip()
                        
                        # Convert to RDL expression
                        rdl_expr = self._convert_expression(expr_text)
                        value = ET.SubElement(param_elem, 'Value')
                        value.text = rdl_expr
        
        # Handle connection expression (data source for subreport)
        connection_expr = jrxml_element.find(f'{{{self.jrxml_namespace}}}connectionExpression')
        if connection_expr is not None and connection_expr.text:
            # In RDL, subreports can share the same data source
            # We'll use the default data source name
            # Note: RDL doesn't have a direct equivalent, but we can note it
            pass  # RDL subreports typically use the same data source context

    def _convert_expression(self, jrxml_expr: str) -> str:
        """Convert JRXML expression to RDL expression."""
        # Remove CDATA wrapper if present
        expr = jrxml_expr.strip()
        if expr.startswith('<![CDATA[') and expr.endswith(']]>'):
            expr = expr[9:-3].strip()
        
        # Convert field references
        expr = re.sub(r'\$F\{([^}]+)\}', r'=Fields!\1.Value', expr)
        
        # Convert parameter references
        expr = re.sub(r'\$P\{([^}]+)\}', r'=Parameters!\1.Value', expr)
        
        # Convert variable references
        expr = re.sub(r'\$V\{([^}]+)\}', r'=Variables!\1.Value', expr)
        
        # Convert Java date expressions to SSRS/VB.NET
        # new SimpleDateFormat("MMMMM yy").format(new Date())
        expr = re.sub(r'new SimpleDateFormat\("([^"]+)"\)\.format\(new Date\(\)\)', 
                     r'=Format(Now(), "\1")', expr)
        
        # new SimpleDateFormat("format").format(variable)
        expr = re.sub(r'new SimpleDateFormat\("([^"]+)"\)\.format\(([^)]+)\)', 
                     r'=Format(\2, "\1")', expr)
        
        # Convert new Date() to Now()
        expr = re.sub(r'new Date\(\)', 'Now()', expr)
        
        # Convert java.util.Date references
        expr = re.sub(r'java\.util\.Date', 'DateTime', expr)
        
        # Convert string concatenation
        expr = re.sub(r'\+', ' & ', expr)
        
        # Convert Java boolean expressions
        expr = re.sub(r'Boolean\.TRUE', 'True', expr)
        expr = re.sub(r'Boolean\.FALSE', 'False', expr)
        
        # Convert Java null checks
        expr = re.sub(r'== null', 'Is Nothing', expr)
        expr = re.sub(r'!= null', 'IsNot Nothing', expr)
        
        # Convert Java string methods
        expr = re.sub(r'\.equals\("([^"]+)"\)', r'= "\1"', expr)
        expr = re.sub(r'\.length\(\)', '.Length', expr)
        expr = re.sub(r'\.isEmpty\(\)', '= ""', expr)
        
        # If it's not already an RDL expression (doesn't start with =), make it one
        if not expr.startswith('=') and not expr.startswith('"') and not expr.isdigit():
            expr = f'="{expr}"'
        
        return expr

    def _convert_page_settings(self, jrxml_root: ET.Element, rdl_root: ET.Element):
        """Convert page settings from JRXML to RDL format."""
        report_sections = rdl_root.find('ReportSections')
        report_section = report_sections.find('ReportSection')
        
        # Reuse existing Page element if one was already created, otherwise create it
        page = report_section.find('Page')
        if page is None:
            page = ET.SubElement(report_section, 'Page')
        
        # Clear any existing simple children we are about to set to avoid duplicates of the same tag
        # Only remove the first-level settings we control
        for tag in ['PageHeader', 'PageFooter', 'PageHeight', 'PageWidth', 'LeftMargin', 'RightMargin', 'TopMargin', 'BottomMargin', 'ColumnSpacing', 'Style']:
            existing = page.find(tag)
            if existing is not None:
                page.remove(existing)
        
        # Page header
        page_header = ET.SubElement(page, 'PageHeader')
        page_header_height = ET.SubElement(page_header, 'Height')
        page_header_height.text = '10mm'
        
        # Page footer
        page_footer = ET.SubElement(page, 'PageFooter')
        page_footer_height = ET.SubElement(page_footer, 'Height')
        page_footer_height.text = '10mm'
        
        # Page dimensions
        page_height = ET.SubElement(page, 'PageHeight')
        page_height.text = f"{self.page_height}mm"
        
        page_width = ET.SubElement(page, 'PageWidth')
        page_width.text = f"{self.page_width}mm"
        
        # Margins
        left_margin = ET.SubElement(page, 'LeftMargin')
        left_margin.text = f"{self._convert_units(jrxml_root.get('leftMargin', '20'))}mm"
        
        right_margin = ET.SubElement(page, 'RightMargin')
        right_margin.text = f"{self._convert_units(jrxml_root.get('rightMargin', '20'))}mm"
        
        top_margin = ET.SubElement(page, 'TopMargin')
        top_margin.text = f"{self._convert_units(jrxml_root.get('topMargin', '20'))}mm"
        
        bottom_margin = ET.SubElement(page, 'BottomMargin')
        bottom_margin.text = f"{self._convert_units(jrxml_root.get('bottomMargin', '20'))}mm"
        
        # Column spacing
        column_spacing = ET.SubElement(page, 'ColumnSpacing')
        column_spacing.text = '0.13cm'
        
        # Page style
        page_style = ET.SubElement(page, 'Style')

    def _convert_units(self, value: str) -> float:
        """Convert JRXML units (typically pixels) to millimeters."""
        try:
            # Remove any unit suffix
            numeric_value = float(re.sub(r'[^\d.]', '', value))
            # Convert pixels to mm (assuming 96 DPI: 1 pixel = 0.264583 mm)
            return round(numeric_value * 0.264583, 2)
        except (ValueError, TypeError):
            return 0.0

    def _write_rdl_file(self, rdl_root: ET.Element, output_path: str):
        """Write the RDL XML to file with proper formatting."""
        # Create a pretty-printed XML string
        self._indent_xml(rdl_root)
        
        # Write to file
        tree = ET.ElementTree(rdl_root)
        tree.write(output_path, encoding='utf-8', xml_declaration=True)

    def _indent_xml(self, elem: ET.Element, level: int = 0):
        """Add indentation to XML elements for better readability."""
        indent = "\n" + level * "  "
        if len(elem):
            if not elem.text or not elem.text.strip():
                elem.text = indent + "  "
            if not elem.tail or not elem.tail.strip():
                elem.tail = indent
            for child in elem:
                self._indent_xml(child, level + 1)
            if not child.tail or not child.tail.strip():
                child.tail = indent
        else:
            if level and (not elem.tail or not elem.tail.strip()):
                elem.tail = indent


def main():
    """Main function to run the converter."""
    parser = argparse.ArgumentParser(
        description='Convert JRXML files to RDL format',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python jrxml_to_rdl_converter.py input.jrxml
  python jrxml_to_rdl_converter.py input.jrxml output.rdl
        """
    )
    parser.add_argument('input_file', help='Path to the input JRXML file')
    parser.add_argument('output_file', nargs='?', help='Path to the output RDL file (optional)')
    parser.add_argument('-v', '--verbose', action='store_true', help='Enable verbose output')
    
    args = parser.parse_args()
    
    # Validate input file exists
    input_path = Path(args.input_file)
    if not input_path.exists():
        print(f"Error: Input file '{args.input_file}' does not exist.", file=sys.stderr)
        sys.exit(1)
    
    if not input_path.suffix.lower() == '.jrxml':
        print(f"Warning: Input file does not have .jrxml extension.", file=sys.stderr)
    
    try:
        converter = JRXMLToRDLConverter()
        converted_file = converter.convert(str(input_path), args.output_file)
        
        if args.verbose:
            print(f"Conversion completed successfully!")
            print(f"Input file: {input_path}")
            print(f"Output file: {converted_file}")
            
    except Exception as e:
        print(f"Error: {str(e)}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()

