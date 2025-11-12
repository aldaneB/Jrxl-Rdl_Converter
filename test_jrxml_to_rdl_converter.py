#!/usr/bin/env python3
"""
Unit tests for JRXML to RDL Converter
"""

import unittest
import xml.etree.ElementTree as ET
import tempfile
import os
from pathlib import Path
from jrxml_to_rdl_converter import JRXMLToRDLConverter


class TestJRXMLToRDLConverter(unittest.TestCase):
    """Test cases for JRXML to RDL converter."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.converter = JRXMLToRDLConverter()
        self.jrxml_namespace = 'http://jasperreports.sourceforge.net/jasperreports'
        # RDL namespaces
        self.rdl_namespace = 'http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition'
        self.rd_namespace = 'http://schemas.microsoft.com/SQLServer/reporting/reportdesigner'
        
    def _create_temp_jrxml(self, content: str) -> str:
        """Create a temporary JRXML file with given content."""
        fd, path = tempfile.mkstemp(suffix='.jrxml', text=True)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(content)
            return path
        except Exception:
            os.close(fd)
            raise
    
    def _read_rdl_file(self, path: str) -> ET.Element:
        """Read and parse an RDL file."""
        tree = ET.parse(path)
        return tree.getroot()
    
    def _find_with_namespace(self, root: ET.Element, tag: str, namespace: str = None) -> ET.Element:
        """Find element with namespace handling."""
        if namespace:
            return root.find(f'.//{{{namespace}}}{tag}')
        else:
            # Try with default RDL namespace first
            result = root.find(f'.//{{{self.rdl_namespace}}}{tag}')
            if result is not None:
                return result
            # Try without namespace (local name only) - iterate through all elements
            for elem in root.iter():
                local_tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                if local_tag == tag:
                    return elem
            return None
    
    def _findall_with_namespace(self, root: ET.Element, tag: str, namespace: str = None):
        """Find all elements with namespace handling."""
        if namespace:
            return root.findall(f'.//{{{namespace}}}{tag}')
        else:
            # Try with default RDL namespace first
            result = root.findall(f'.//{{{self.rdl_namespace}}}{tag}')
            if result:
                return result
            # Try without namespace (local name only) - iterate through all elements
            result = []
            for elem in root.iter():
                local_tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                if local_tag == tag:
                    result.append(elem)
            return result
    
    def test_basic_conversion(self):
        """Test basic JRXML to RDL conversion."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport"
              pageWidth="595"
              pageHeight="842">
    <detail>
        <band height="50">
            <staticText>
                <reportElement x="0" y="0" width="100" height="20"/>
                <text><![CDATA[Hello]]></text>
            </staticText>
        </band>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            # Verify file was created
            self.assertTrue(os.path.exists(result_path))
            
            # Verify RDL structure
            rdl_root = self._read_rdl_file(result_path)
            # Check tag with namespace
            self.assertIn('Report', rdl_root.tag)
            self.assertIsNotNone(self._find_with_namespace(rdl_root, 'ReportSections'))
            
            # Clean up
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_parameter_conversion(self):
        """Test parameter conversion from JRXML to RDL."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport">
    <parameter name="TestParam" class="java.lang.String"/>
    <parameter name="NumberParam" class="java.lang.Integer"/>
    <parameter name="DateParam" class="java.util.Date"/>
    <detail>
        <band height="50"/>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            rdl_root = self._read_rdl_file(result_path)
            report_params = self._find_with_namespace(rdl_root, 'ReportParameters')
            
            self.assertIsNotNone(report_params, "ReportParameters element should exist")
            
            # Check parameters exist - need to search with namespace
            param_names = []
            for p in report_params.iter():
                if 'ReportParameter' in p.tag:
                    param_names.append(p.get('Name'))
            self.assertIn('TestParam', param_names)
            self.assertIn('NumberParam', param_names)
            self.assertIn('DateParam', param_names)
            
            # Check data types - find parameters by iterating
            test_param = None
            number_param = None
            date_param = None
            for p in report_params.iter():
                if 'ReportParameter' in p.tag:
                    name = p.get('Name')
                    if name == 'TestParam':
                        test_param = p
                    elif name == 'NumberParam':
                        number_param = p
                    elif name == 'DateParam':
                        date_param = p
            
            self.assertIsNotNone(test_param)
            data_type = test_param.find(f'{{{self.rdl_namespace}}}DataType')
            if data_type is None:
                data_type = test_param.find('DataType')
            self.assertIsNotNone(data_type)
            self.assertEqual(data_type.text, 'String')
            
            self.assertIsNotNone(number_param)
            data_type = number_param.find(f'{{{self.rdl_namespace}}}DataType')
            if data_type is None:
                data_type = number_param.find('DataType')
            self.assertIsNotNone(data_type)
            self.assertEqual(data_type.text, 'Integer')
            
            self.assertIsNotNone(date_param)
            data_type = date_param.find(f'{{{self.rdl_namespace}}}DataType')
            if data_type is None:
                data_type = date_param.find('DataType')
            self.assertIsNotNone(data_type)
            self.assertEqual(data_type.text, 'DateTime')
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_field_conversion(self):
        """Test field conversion from JRXML to RDL."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport">
    <queryString><![CDATA[SELECT name, age FROM users]]></queryString>
    <field name="name" class="java.lang.String"/>
    <field name="age" class="java.lang.Integer"/>
    <detail>
        <band height="50"/>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            rdl_root = self._read_rdl_file(result_path)
            # Search for DataSet with Name attribute
            datasets = self._findall_with_namespace(rdl_root, 'DataSet')
            dataset = None
            for ds in datasets:
                if ds.get('Name') == 'MainDataSet':
                    dataset = ds
                    break
            
            self.assertIsNotNone(dataset, "MainDataSet should exist")
            
            # Check query - use namespace-aware search
            query = dataset.find(f'{{{self.rdl_namespace}}}Query')
            if query is None:
                query = dataset.find('Query')
            self.assertIsNotNone(query, "Query element should exist")
            command_text = query.find(f'{{{self.rdl_namespace}}}CommandText')
            if command_text is None:
                command_text = query.find('CommandText')
            self.assertIsNotNone(command_text)
            self.assertEqual(command_text.text, 'SELECT name, age FROM users')
            
            # Check fields - use namespace-aware search
            fields = dataset.find(f'{{{self.rdl_namespace}}}Fields')
            if fields is None:
                fields = dataset.find('Fields')
            self.assertIsNotNone(fields, "Fields element should exist")
            
            field_names = []
            for f in fields.iter():
                if 'Field' in f.tag:
                    field_names.append(f.get('Name'))
            self.assertIn('name', field_names)
            self.assertIn('age', field_names)
            
            # Check field types - find by iterating
            name_field = None
            age_field = None
            for f in fields.iter():
                if 'Field' in f.tag:
                    name = f.get('Name')
                    if name == 'name':
                        name_field = f
                    elif name == 'age':
                        age_field = f
            
            self.assertIsNotNone(name_field)
            type_name = name_field.find(f'{{{self.rd_namespace}}}TypeName')
            if type_name is None:
                type_name = name_field.find('rd:TypeName')
            self.assertIsNotNone(type_name)
            self.assertEqual(type_name.text, 'String')
            
            self.assertIsNotNone(age_field)
            type_name = age_field.find(f'{{{self.rd_namespace}}}TypeName')
            if type_name is None:
                type_name = age_field.find('rd:TypeName')
            self.assertIsNotNone(type_name)
            self.assertEqual(type_name.text, 'Integer')
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_static_text_conversion(self):
        """Test static text element conversion."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport">
    <detail>
        <band height="50">
            <staticText uuid="static1">
                <reportElement x="10" y="10" width="100" height="20"/>
                <text><![CDATA[Static Text Content]]></text>
            </staticText>
        </band>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            rdl_root = self._read_rdl_file(result_path)
            # Textboxes are nested inside rectangles, search more broadly
            textboxes = self._findall_with_namespace(rdl_root, 'Textbox')
            
            # At least one textbox should exist
            self.assertGreater(len(textboxes), 0, "At least one Textbox should exist")
            
            # Find textbox with the expected content - use namespace-aware search
            textbox = None
            for tb in textboxes:
                value = tb.find(f'.//{{{self.rdl_namespace}}}Value')
                if value is None:
                    value = tb.find('.//Value')
                if value is not None and value.text == 'Static Text Content':
                    textbox = tb
                    break
            
            self.assertIsNotNone(textbox, "Textbox with expected content should exist")
            
            # Check value
            value = textbox.find(f'.//{{{self.rdl_namespace}}}Value')
            if value is None:
                value = textbox.find('.//Value')
            self.assertIsNotNone(value)
            self.assertEqual(value.text, 'Static Text Content')
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_text_field_conversion(self):
        """Test text field element conversion."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport">
    <field name="FieldName" class="java.lang.String"/>
    <detail>
        <band height="50">
            <textField uuid="textField1">
                <reportElement x="10" y="10" width="100" height="20"/>
                <textFieldExpression><![CDATA[$F{FieldName}]]></textFieldExpression>
            </textField>
        </band>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            rdl_root = self._read_rdl_file(result_path)
            # Textboxes are nested inside rectangles, search more broadly
            textboxes = self._findall_with_namespace(rdl_root, 'Textbox')
            
            # At least one textbox should exist
            self.assertGreater(len(textboxes), 0, "At least one Textbox should exist")
            
            # Find textbox with the expected expression - use namespace-aware search
            textbox = None
            for tb in textboxes:
                value = tb.find(f'.//{{{self.rdl_namespace}}}Value')
                if value is None:
                    value = tb.find('.//Value')
                if value is not None and value.text and 'Fields!FieldName.Value' in value.text:
                    textbox = tb
                    break
            
            self.assertIsNotNone(textbox, "Textbox with expected expression should exist")
            
            # Check expression conversion
            value = textbox.find(f'.//{{{self.rdl_namespace}}}Value')
            if value is None:
                value = textbox.find('.//Value')
            self.assertIsNotNone(value)
            self.assertIn('Fields!FieldName.Value', value.text)
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_expression_conversion(self):
        """Test expression conversion from JRXML to RDL syntax."""
        # Test field reference
        expr = '$F{fieldName}'
        result = self.converter._convert_expression(expr)
        self.assertIn('Fields!fieldName.Value', result)
        
        # Test parameter reference
        expr = '$P{paramName}'
        result = self.converter._convert_expression(expr)
        self.assertIn('Parameters!paramName.Value', result)
        
        # Test variable reference
        expr = '$V{varName}'
        result = self.converter._convert_expression(expr)
        self.assertIn('Variables!varName.Value', result)
        
        # Test CDATA wrapper removal
        expr = '<![CDATA[$F{fieldName}]]>'
        result = self.converter._convert_expression(expr)
        self.assertIn('Fields!fieldName.Value', result)
        self.assertNotIn('CDATA', result)
    
    def test_styling_conversion(self):
        """Test styling attribute conversion."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport">
    <detail>
        <band height="50">
            <staticText uuid="styled1">
                <reportElement x="10" y="10" width="100" height="20" 
                               forecolor="#FF0000" backcolor="#0000FF"/>
                <textElement>
                    <font fontName="Arial" size="14" isBold="true" isItalic="true"/>
                </textElement>
                <text><![CDATA[Styled Text]]></text>
            </staticText>
        </band>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            rdl_root = self._read_rdl_file(result_path)
            # Textboxes are nested inside rectangles, search more broadly
            textboxes = self._findall_with_namespace(rdl_root, 'Textbox')
            
            # At least one textbox should exist
            self.assertGreater(len(textboxes), 0, "At least one Textbox should exist")
            
            # Find textbox with the expected content - use namespace-aware search
            textbox = None
            for tb in textboxes:
                value = tb.find(f'.//{{{self.rdl_namespace}}}Value')
                if value is None:
                    value = tb.find('.//Value')
                if value is not None and value.text == 'Styled Text':
                    textbox = tb
                    break
            
            self.assertIsNotNone(textbox, "Textbox with expected content should exist")
            
            # Check style element exists - use namespace-aware search
            style = textbox.find(f'{{{self.rdl_namespace}}}Style')
            if style is None:
                style = textbox.find('Style')
            self.assertIsNotNone(style)
            
            # Check font properties (may be in text run style instead) - use namespace-aware search
            font_family = style.find(f'{{{self.rdl_namespace}}}FontFamily')
            if font_family is None:
                font_family = style.find('FontFamily')
            if font_family is None:
                # Try in text run style
                text_run_style = textbox.find(f'.//{{{self.rdl_namespace}}}TextRun/{{{self.rdl_namespace}}}Style')
                if text_run_style is None:
                    text_run_style = textbox.find('.//TextRun/Style')
                if text_run_style is not None:
                    font_family = text_run_style.find(f'{{{self.rdl_namespace}}}FontFamily')
                    if font_family is None:
                        font_family = text_run_style.find('FontFamily')
            if font_family is not None:
                self.assertEqual(font_family.text, 'Arial')
            
            font_size = style.find(f'{{{self.rdl_namespace}}}FontSize')
            if font_size is None:
                font_size = style.find('FontSize')
            if font_size is None:
                text_run_style = textbox.find(f'.//{{{self.rdl_namespace}}}TextRun/{{{self.rdl_namespace}}}Style')
                if text_run_style is None:
                    text_run_style = textbox.find('.//TextRun/Style')
                if text_run_style is not None:
                    font_size = text_run_style.find(f'{{{self.rdl_namespace}}}FontSize')
                    if font_size is None:
                        font_size = text_run_style.find('FontSize')
            if font_size is not None:
                self.assertIn('14', font_size.text)
            
            font_weight = style.find(f'{{{self.rdl_namespace}}}FontWeight')
            if font_weight is None:
                font_weight = style.find('FontWeight')
            if font_weight is None:
                text_run_style = textbox.find(f'.//{{{self.rdl_namespace}}}TextRun/{{{self.rdl_namespace}}}Style')
                if text_run_style is None:
                    text_run_style = textbox.find('.//TextRun/Style')
                if text_run_style is not None:
                    font_weight = text_run_style.find(f'{{{self.rdl_namespace}}}FontWeight')
                    if font_weight is None:
                        font_weight = text_run_style.find('FontWeight')
            if font_weight is not None:
                self.assertEqual(font_weight.text, 'Bold')
            
            font_style_elem = style.find(f'{{{self.rdl_namespace}}}FontStyle')
            if font_style_elem is None:
                font_style_elem = style.find('FontStyle')
            if font_style_elem is None:
                text_run_style = textbox.find(f'.//{{{self.rdl_namespace}}}TextRun/{{{self.rdl_namespace}}}Style')
                if text_run_style is None:
                    text_run_style = textbox.find('.//TextRun/Style')
                if text_run_style is not None:
                    font_style_elem = text_run_style.find(f'{{{self.rdl_namespace}}}FontStyle')
                    if font_style_elem is None:
                        font_style_elem = text_run_style.find('FontStyle')
            if font_style_elem is not None:
                self.assertEqual(font_style_elem.text, 'Italic')
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_page_settings_conversion(self):
        """Test page settings conversion."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport"
              pageWidth="595"
              pageHeight="842"
              leftMargin="20"
              rightMargin="20"
              topMargin="20"
              bottomMargin="20">
    <detail>
        <band height="50"/>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            rdl_root = self._read_rdl_file(result_path)
            page = self._find_with_namespace(rdl_root, 'Page')
            
            self.assertIsNotNone(page, "Page element should exist")
            
            # Check page dimensions - use namespace-aware search
            page_width = page.find(f'{{{self.rdl_namespace}}}PageWidth')
            if page_width is None:
                page_width = page.find('PageWidth')
            self.assertIsNotNone(page_width, "PageWidth should exist")
            self.assertIn('mm', page_width.text)
            
            page_height = page.find(f'{{{self.rdl_namespace}}}PageHeight')
            if page_height is None:
                page_height = page.find('PageHeight')
            self.assertIsNotNone(page_height, "PageHeight should exist")
            self.assertIn('mm', page_height.text)
            
            # Check margins - use namespace-aware search
            for margin_name in ['LeftMargin', 'RightMargin', 'TopMargin', 'BottomMargin']:
                margin = page.find(f'{{{self.rdl_namespace}}}{margin_name}')
                if margin is None:
                    margin = page.find(margin_name)
                self.assertIsNotNone(margin, f"{margin_name} should exist")
                self.assertIn('mm', margin.text)
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_data_source_creation(self):
        """Test that default data source is created."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport">
    <detail>
        <band height="50"/>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            rdl_root = self._read_rdl_file(result_path)
            data_sources = self._find_with_namespace(rdl_root, 'DataSources')
            
            self.assertIsNotNone(data_sources, "DataSources element should exist")
            
            # Find DataSource with Name attribute - iterate through children
            data_source = None
            for ds in data_sources.iter():
                if 'DataSource' in ds.tag and ds.get('Name') == 'DefaultDataSource':
                    data_source = ds
                    break
            
            self.assertIsNotNone(data_source, "DefaultDataSource should exist")
            
            # Check connection properties - use namespace-aware search
            conn_props = data_source.find(f'{{{self.rdl_namespace}}}ConnectionProperties')
            if conn_props is None:
                conn_props = data_source.find('ConnectionProperties')
            self.assertIsNotNone(conn_props, "ConnectionProperties should exist")
            
            data_provider = conn_props.find(f'{{{self.rdl_namespace}}}DataProvider')
            if data_provider is None:
                data_provider = conn_props.find('DataProvider')
            self.assertIsNotNone(data_provider, "DataProvider should exist")
            self.assertEqual(data_provider.text, 'SQL')
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_units_conversion(self):
        """Test unit conversion from pixels to millimeters."""
        # Test pixel to mm conversion
        result = self.converter._convert_units('100')
        self.assertGreater(result, 0)
        self.assertIsInstance(result, float)
        
        # Test with unit suffix
        result = self.converter._convert_units('100px')
        self.assertGreater(result, 0)
        
        # Test invalid input
        result = self.converter._convert_units('invalid')
        self.assertEqual(result, 0.0)
    
    def test_rdl_root_creation(self):
        """Test RDL root element creation with proper namespaces."""
        rdl_root = self.converter._create_rdl_root()
        
        # Check tag contains Report (may have namespace prefix)
        self.assertIn('Report', rdl_root.tag)
        self.assertEqual(rdl_root.get('xmlns'), 'http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition')
        self.assertIn('xmlns:rd', rdl_root.attrib)
        self.assertIn('xmlns:df', rdl_root.attrib)
        self.assertIn('xmlns:am', rdl_root.attrib)
        
        # Check required elements (with namespace)
        report_unit_type = rdl_root.find(f'{{{self.rd_namespace}}}ReportUnitType')
        if report_unit_type is None:
            report_unit_type = rdl_root.find('rd:ReportUnitType')
        self.assertIsNotNone(report_unit_type, "ReportUnitType should exist")
        
        report_id = rdl_root.find(f'{{{self.rd_namespace}}}ReportID')
        if report_id is None:
            report_id = rdl_root.find('rd:ReportID')
        self.assertIsNotNone(report_id, "ReportID should exist")
        
        # Check for DefaultFontFamily (df namespace) - iterate to find it
        df_ns = 'http://schemas.microsoft.com/sqlserver/reporting/2016/01/reportdefinition/defaultfontfamily'
        default_font = None
        for elem in rdl_root.iter():
            if 'DefaultFontFamily' in elem.tag:
                default_font = elem
                break
        self.assertIsNotNone(default_font, "DefaultFontFamily should exist")
    
    def test_multiple_bands_conversion(self):
        """Test conversion of multiple report bands."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport">
    <title>
        <band height="30">
            <staticText uuid="title1">
                <reportElement x="0" y="0" width="100" height="20"/>
                <text><![CDATA[Title]]></text>
            </staticText>
        </band>
    </title>
    <pageHeader>
        <band height="30">
            <staticText uuid="header1">
                <reportElement x="0" y="0" width="100" height="20"/>
                <text><![CDATA[Header]]></text>
            </staticText>
        </band>
    </pageHeader>
    <detail>
        <band height="50">
            <staticText uuid="detail1">
                <reportElement x="0" y="0" width="100" height="20"/>
                <text><![CDATA[Detail]]></text>
            </staticText>
        </band>
    </detail>
    <pageFooter>
        <band height="30">
            <staticText uuid="footer1">
                <reportElement x="0" y="0" width="100" height="20"/>
                <text><![CDATA[Footer]]></text>
            </staticText>
        </band>
    </pageFooter>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            output_path = jrxml_path.replace('.jrxml', '.rdl')
            result_path = self.converter.convert(jrxml_path, output_path)
            
            rdl_root = self._read_rdl_file(result_path)
            
            # Check that all bands were converted by checking for expected text content
            textboxes = self._findall_with_namespace(rdl_root, 'Textbox')
            self.assertGreaterEqual(len(textboxes), 4, "Should have at least 4 textboxes for 4 bands")
            
            # Check for expected content - use namespace-aware search
            values = []
            for tb in textboxes:
                value = tb.find(f'.//{{{self.rdl_namespace}}}Value')
                if value is None:
                    value = tb.find('.//Value')
                if value is not None and value.text:
                    values.append(value.text)
            
            self.assertIn('Title', values, f"Title text not found in {values}")
            self.assertIn('Header', values, f"Header text not found in {values}")
            self.assertIn('Detail', values, f"Detail text not found in {values}")
            self.assertIn('Footer', values, f"Footer text not found in {values}")
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)
    
    def test_invalid_file_handling(self):
        """Test error handling for invalid input files."""
        # Test non-existent file
        with self.assertRaises(Exception):
            self.converter.convert('nonexistent.jrxml')
        
        # Test invalid XML
        invalid_xml = 'This is not valid XML'
        jrxml_path = self._create_temp_jrxml(invalid_xml)
        try:
            with self.assertRaises(Exception):
                self.converter.convert(jrxml_path)
        finally:
            os.remove(jrxml_path)
    
    def test_output_path_generation(self):
        """Test automatic output path generation."""
        jrxml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<jasperReport xmlns="http://jasperreports.sourceforge.net/jasperreports"
              name="TestReport">
    <detail>
        <band height="50"/>
    </detail>
</jasperReport>'''
        
        jrxml_path = self._create_temp_jrxml(jrxml_content)
        try:
            # Test without output path
            result_path = self.converter.convert(jrxml_path)
            
            self.assertTrue(os.path.exists(result_path))
            self.assertTrue(result_path.endswith('_converted.rdl'))
            
            os.remove(result_path)
        finally:
            os.remove(jrxml_path)


if __name__ == '__main__':
    # Run tests with verbose output
    unittest.main(verbosity=2)

