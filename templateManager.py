# coding=utf-8
import os
import sys
import json
from flask import Flask, request, jsonify, render_template


template_dir = './utils/templates'

app = Flask(__name__)

@app.route('/', methods=['GET'])
def index():
    return render_template('index1.html')

@app.route('/api/templates', methods=['GET'])
def get_templates():
    templates = []
    for template in os.listdir(template_dir):
        if template.endswith('.json'):
            templates.append(template)
        
    return jsonify({'templates': templates})

@app.route('/api/templates/operation', methods=['GET'])
def get_template():
    operation = request.args.get('operation', 'get')
    if operation == 'get':
        template_name = request.args.get('template_name')
        template_path = os.path.join(template_dir, template_name)
        with open(template_path, 'r', encoding='utf-8') as f:
            template = json.load(f)
        return jsonify({'template': template})
    elif operation == 'delete':
        template_name = request.args.get('template_name')
        template_path = os.path.join(template_dir, template_name)
        if os.path.exists(template_path):
            os.remove(template_path)
        return jsonify({'message': 'Template deleted successfully'})
    else:
        return jsonify({'error': 'Invalid operation'})


@app.route('/api/templates/upload', methods=['POST'])
def upload_template():
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    template_name = data.get('template_name')
    template_content = data.get('template_content')
    if not template_name.endswith('.json'):
        template_name += '.json'
    template_path = os.path.join(template_dir, template_name)
    with open(template_path, 'w', encoding='utf-8') as f:
        json.dump(template_content, f, ensure_ascii=False, indent=2)
    return jsonify({'message': 'Template saved', 'template_name': template_name})



app.run(host='0.0.0.0', port=5000, debug=True)
