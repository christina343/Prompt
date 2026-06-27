import uuid
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from streamlit_agraph import agraph, Node, Edge, Config as AgraphConfig
import json
from config import Config
from openai_manager import OpenAIManager
from gemini_manager import GeminiManager
from workflow_engine import WorkflowEngine
from template_library import PromptTemplateLibrary
from database import DatabaseManager

# Initialize session state
if 'workflow_engine' not in st.session_state:
    st.session_state.workflow_engine = None
if 'current_workflow_id' not in st.session_state:
    st.session_state.current_workflow_id = None
if 'workflows' not in st.session_state:
    st.session_state.workflows = {}
if 'current_user_id' not in st.session_state:
    st.session_state.current_user_id = None

def initialize_managers():
    """Initialize all managers"""
    # Set default user ID
    st.session_state.current_user_id = "default_user"
    
    # Initialize OpenAI manager if not already done
    if 'openai_manager' not in st.session_state:
        # Use Config for API key, falling back to user input if not set
        openai_key = Config.OPENAI_API_KEY or st.secrets.get("OPENAI_API_KEY") or st.text_input(
            "Enter OpenAI API Key",
            type="password",
            help="Your key will not be stored permanently"
        )
        if openai_key:
            try:
                st.session_state.openai_manager = OpenAIManager(openai_key, default_model=Config.OPENAI_DEFAULT_MODEL)
            except Exception as e:
                st.error(f"OpenAI API initialization error: {str(e)}")
                return False
    
    # Initialize Gemini manager if not already done
    if 'gemini_manager' not in st.session_state:
        gemini_key = Config.GEMINI_API_KEY or st.secrets.get("GEMINI_API_KEY") or st.text_input(
            "Enter Gemini API Key",
            type="password",
            help="Your key will not be stored permanently"
        )
        if gemini_key:
            try:
                st.session_state.gemini_manager = GeminiManager(gemini_key, default_model=Config.GEMINI_DEFAULT_MODEL)
            except Exception as e:
                st.error(f"Gemini API initialization error: {str(e)}")
                return False
    
    # Initialize other components if we have at least one model manager
    if 'openai_manager' in st.session_state or 'gemini_manager' in st.session_state:
        try:
            st.session_state.db_manager = DatabaseManager()
            # Initialize database with current user
            st.session_state.db_manager.init_db(st.session_state.current_user_id)
            st.session_state.workflow_engine = WorkflowEngine(
                st.session_state.db_manager,
                st.session_state.openai_manager if 'openai_manager' in st.session_state else None,
                st.session_state.gemini_manager if 'gemini_manager' in st.session_state else None
            )
            st.session_state.template_library = PromptTemplateLibrary(templates_dir=Config.TEMPLATES_DIR)
            return True
        except Exception as e:
            st.error(f"Database initialization error: {str(e)}")
            return False
    
    st.warning("Please enter at least one API key to continue")
    return False

def main():
    # Initialize configuration
    try:
        config = Config.initialize()
    except Exception as e:
        st.error(f"Configuration error: {str(e)}")
        st.warning("Please check your environment variables and restart the application.")
        return
    
    st.set_page_config(page_title="PromptForge", page_icon="🔧", layout="wide")
    
    st.title(" PromptForge")
    st.markdown("*An End-to-End Platform for Designing, Testing, and Deploying Prompt Workflows*")
    
    if not initialize_managers():
        st.warning("Please enter your OpenAI API key to continue.")
        return
    
    # Sidebar navigation
    st.sidebar.title("Navigation")
    page = st.sidebar.selectbox("Choose a page", [
        "🏠 Home",
        "🧱 Workflow Builder",
        "📚 Template Library",
        "🔬 Model Comparison Lab",
        "🧪 Model Tester",
        "👥 Collaboration",
        "📤 Export & Deploy"
    ])
    
    if page == "🏠 Home":
        show_home_page()
    elif page == "🧱 Workflow Builder":
        show_workflow_builder()
    elif page == "📚 Template Library":
        show_template_library()
    elif page == "🔬 Model Comparison Lab":
        show_model_comparison_lab()    
    elif page == "🧪 Model Tester":
        show_model_tester()
    elif page == "👥 Collaboration":
        show_collaboration()
    elif page == "📤 Export & Deploy":
        show_export_deploy()

def show_home_page():
    """Home page with overview and getting started"""    

    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Getting Started")
        st.markdown("""
        1. **Create a Workflow**: Design your prompt chain in the Workflow Builder
        2. **Test & Tune**: Experiment with different models and parameters
        3. **Deploy**: Export as API or script for production use
        """)
    
    with col2:
        st.subheader("📊 Your Workflows")
        workflows = st.session_state.workflow_engine.workflows
        if workflows:
            for wf_id, wf_data in workflows.items():
                st.write(f"• **{wf_data['name']}** - {len(wf_data['nodes'])} nodes")
        else:
            st.info("No workflows created yet. Start building in the Workflow Builder!")
    
    # Feature highlights
    st.subheader("Comprehensive Features")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        **🧱 Visual Workflow Builder**
        - Node connections
        - Branching logic
        - Template library integration
        - Real-time testing
        
        **📚 Template Management**
        - Pre-built prompt templates
        - Custom template creation
        - Template categorization
        """)
    
    with col2:
        st.markdown("""
        **🔬 Model Testing & Comparison**
        - Multi-model support (GPT-3.5, GPT-4)
        - Parameter tuning
        - Side-by-side comparisons
        - Performance metrics
        
        **👥 Collaboration Tools**
        - Team management
        - Comments and feedback
        - Workflow history
        - Cloning system
        """)
    
    with col3:
        st.markdown("""
        **📤 Deployment Options**
        - API export
        - Script generation
        - FastAPI integration
        - Json configuration
        """)

def show_workflow_builder():
    """Workflow builder interface"""
    st.header("🧱 Workflow Builder")
    
    # Workflow management
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.subheader("Current Workflow")
        
        # Create new workflow
        with st.expander("Create New Workflow"):
            wf_name = st.text_input("Workflow Name")
            wf_description = st.text_area("Description")
            if st.button("Create Workflow"):
                if wf_name:
                    try:
                        wf_id = st.session_state.workflow_engine.create_workflow(wf_name, wf_description, [])
                        if wf_id:
                            st.session_state.current_workflow_id = wf_id
                            st.success(f"Workflow '{wf_name}' created!")
                            st.session_state.db_manager.add_history(
                                action="create_workflow",
                                entity_type="workflow",
                                entity_id=wf_id,
                                user_id=st.session_state.current_user_id,
                                details={"name": wf_name, "description": wf_description}
                            )
                            st.rerun()
                        else:
                            st.error("Failed to create workflow - check logs")
                    except Exception as e:
                        st.error(f"Workflow creation failed: {str(e)}")
    
    with col2:
        st.subheader("Workflow List")
        workflows = st.session_state.workflow_engine.workflows
        if workflows:
            selected_wf = st.selectbox("Select Workflow", 
                                     options=list(workflows.keys()),
                                     format_func=lambda x: workflows[x]['name'])
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Load Workflow"):
                    try:
                        workflows = st.session_state.workflow_engine.workflows
                        if selected_wf in workflows:
                            st.session_state.current_workflow_id = selected_wf
                            st.rerun()
                        else:
                            st.error("Workflow not found")
                    except Exception as e:
                        st.error(f"Failed to load workflow: {str(e)}")
            with col2:
                if st.button("Delete Workflow", type="secondary"):
                    try:
                        # Use only the workflow engine's delete_workflow method
                        # which already handles the database deletion
                        if st.session_state.workflow_engine.delete_workflow(selected_wf):
                            if st.session_state.current_workflow_id == selected_wf:
                                st.session_state.current_workflow_id = None
                            st.success(f"Workflow deleted!")
                            st.session_state.db_manager.add_history(
                                action="delete_workflow",
                                entity_type="workflow",
                                entity_id=selected_wf,
                                user_id=st.session_state.current_user_id,
                                details={"workflow_name": workflows[selected_wf]['name'] if selected_wf in workflows else "Unknown"}
                            )
                            st.rerun()
                        else:
                            st.error("Failed to delete workflow")
                    except Exception as e:
                        st.error(f"Error deleting workflow: {str(e)}")
    
    # Current workflow editor
    if st.session_state.current_workflow_id:
        workflows = st.session_state.workflow_engine.workflows
        workflow_id = str(st.session_state.current_workflow_id)
        if workflow_id in workflows:
            current_workflow = workflows[workflow_id]
            st.subheader(f"Editing: {current_workflow['name']}")
        else:
            st.warning(f"Selected workflow not found. It may have been deleted. Please select another workflow.")
            st.session_state.current_workflow_id = None
            st.rerun()
        
        # Add new node
        with st.expander("Add New Node"):
            col1, col2 = st.columns(2)
            
            with col1:
                node_type = st.selectbox("Node Type", ["prompt", "condition", "merge"])
                prompt_text = st.text_area("Prompt Template",
                                         placeholder="Enter your prompt here. Use {input} for chaining.",
                                         help="You MUST include {input} variable for workflow chaining")
            
            with col2:
                # Combine available models from both managers
                available_models = []
                if 'openai_manager' in st.session_state:
                    available_models.extend(st.session_state.openai_manager.available_models)
                if 'gemini_manager' in st.session_state:
                    available_models.extend(st.session_state.gemini_manager.available_models)
                
                model = st.selectbox("Model", available_models)
                temperature = st.slider("Temperature", 0.0, 2.0, 0.7)
                max_tokens = st.slider("Max Tokens", 100, 4000, 1000)
            
            if st.button("Add Node"):
                if prompt_text and st.session_state.current_workflow_id:
                    try:
                        # Validate prompt contains proper input/output variables
                        if node_type == "prompt" and "{input}" not in prompt_text:
                            st.warning("Prompt nodes should contain {input} variable for chaining")
                        else:
                            node_id = st.session_state.workflow_engine.add_node(
                                st.session_state.current_workflow_id,
                                node_type,
                                prompt_text,
                                model,
                                temperature=temperature,
                                max_tokens=max_tokens
                            )
                            if node_id:
                                st.success(f"Node added with ID: {node_id[:8]}")
                                st.session_state.db_manager.add_history(
                                    action="add_node",
                                    entity_type="workflow_node",
                                    entity_id=node_id,
                                    user_id=st.session_state.current_user_id,
                                    details={"workflow_id": st.session_state.current_workflow_id, "node_type": node_type}
                                )
                                st.rerun()
                            else:
                                st.error("Failed to add node - check logs")
                    except Exception as e:
                        st.error(f"Node addition failed: {str(e)}")
                elif not prompt_text:
                    st.warning("Please enter a prompt")
                else:
                    st.warning("Please create or select a workflow first")
        
        # Display current nodes
        st.subheader("Workflow Nodes")
        nodes = current_workflow['nodes']
        
        if nodes:
            for i, node in enumerate(nodes):
                with st.expander(f"Node {i+1}: {node['type']} ({node['id'][:8]}):"):
                    col1, col2 = st.columns([4,1])
                    with col1:
                        edited_prompt = st.text_area(
                            "Prompt",
                            value=node['prompt'],
                            key=f"edit_{node['id']}",
                            help="Use {variable} syntax for template variables"
                        )
                    with col2:
                        if st.button("Delete", key=f"delete_{node['id']}"):
                            st.session_state.workflow_engine.delete_node(
                                st.session_state.current_workflow_id,
                                node['id']
                            )
                            st.session_state.db_manager.add_history(
                                action="delete_node",
                                entity_type="workflow_node",
                                entity_id=node['id'],
                                user_id=st.session_state.current_user_id,
                                details={"workflow_id": st.session_state.current_workflow_id, "node_type": node['type']}
                            )
                            st.rerun()
                    
                    if edited_prompt != node['prompt']:
                        st.session_state.workflow_engine.update_node(
                            st.session_state.current_workflow_id,
                            node['id'],
                            {'prompt': edited_prompt}
                        )
                        st.session_state.db_manager.add_history(
                            action="update_node",
                            entity_type="workflow_node",
                            entity_id=node['id'],
                            user_id=st.session_state.current_user_id,
                            details={"workflow_id": st.session_state.current_workflow_id, "changes": {'prompt': edited_prompt}}
                        )
                        st.rerun()
                    
                    st.write(f"Model: {node['model']}")
                    st.write(f"Temperature: {node['temperature']}")
                    st.write(f"Max Tokens: {node['max_tokens']}")
        else:
            st.info("No nodes added yet. Add your first node above!")
        
        # Test workflow
        st.subheader("Test Workflow")
        test_input = st.text_area("Test Input", placeholder="Enter test data here...")
        
        if st.button("Execute Workflow") and test_input:
            with st.spinner("Executing workflow..."):
                try:
                    results = st.session_state.workflow_engine.execute_workflow(
                        st.session_state.current_workflow_id,
                        test_input
                    )
                    st.session_state.db_manager.add_history(
                        action="execute_workflow",
                        entity_type="workflow",
                        entity_id=st.session_state.current_workflow_id,
                        user_id=st.session_state.current_user_id,
                        details={"input_length": len(test_input), "output_summary": "Workflow executed"}
                    )
                    
                    st.subheader("Results")
                    if results:
                        for node_id, result in results.items():
                            with st.expander(f"Node {node_id[:8]} Details"):
                                st.write("### Input")
                                st.text(result.get('input', 'No input'))
                                st.write("### Output")
                                st.text(result.get('output', 'No output'))
                                st.write("### Processing Time")
                                st.text(f"{result.get('processing_time', 0):.2f} seconds")
                    else:
                        st.error("No results returned from workflow execution")
                except Exception as e:
                    st.error(f"Workflow execution failed: {str(e)}")

def show_template_library():
    """Template library interface"""
    st.header("📚 Template Library")
    
    tab1, tab2 = st.tabs(["Workflow Builder Templates", "Model Testing Templates"])
    
    templates = st.session_state.template_library.get_all_templates()
    
    with tab1:
        st.subheader("Workflow Builder Templates")
        workflow_templates = {k:v for k,v in templates.items() if v['category'] == 'workflow'}
        
        if not workflow_templates:
            st.info("No workflow templates available")
        else:
            for template_id, template_data in workflow_templates.items():
                with st.expander(f"{template_data['name']}"):
                    st.write(template_data['description'])
                    st.code(template_data['prompt'])
                    
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button(f"Use in Workflow", key=f"use_wf_{template_id}"):
                            if st.session_state.current_workflow_id:
                                node_id = st.session_state.workflow_engine.add_node(
                                    st.session_state.current_workflow_id,
                                    "prompt",
                                    template_data['prompt'],
                                    st.session_state.openai_manager.default_model
                                )
                                st.success(f"Template added as node: {node_id[:8]}")
                                st.session_state.db_manager.add_history(
                                    action="use_template_in_workflow",
                                    entity_type="template",
                                    entity_id=template_id,
                                    user_id=st.session_state.current_user_id,
                                    details={"workflow_id": st.session_state.current_workflow_id, "template_name": template_data['name']}
                                )
                                st.rerun()
                            else:
                                st.warning("Please create or select a workflow first")
                    with col2:
                        if st.button(f"Delete", key=f"delete_wf_{template_id}"):
                            st.session_state.template_library.delete_template(template_id)
                            st.success("Template deleted")
                            st.rerun()

        # Add template form
        with st.expander("Add New Workflow Template"):
            with st.form("add_workflow_template"):
                name = st.text_input("Template Name")
                prompt = st.text_area("Prompt Template (use {variables})")
                description = st.text_area("Description")
                
                if st.form_submit_button("Add Template"):
                    if name and prompt:
                        template_data = {
                            "id": str(uuid.uuid4()),
                            "name": name,
                            "category": "workflow",
                            "prompt": prompt,
                            "description": description
                        }
                        st.session_state.template_library.add_custom_template(
                            template_data['id'], template_data
                        )
                        st.success("Template added!")
                        st.rerun()
    
    with tab2:
        st.subheader("Model Testing Templates")
        model_templates = {k:v for k,v in templates.items() if v['category'] != 'workflow'}
        
        if not model_templates:
            st.info("No model testing templates available")
        else:
            for template_id, template_data in model_templates.items():
                with st.expander(f"{template_data['name']} - {template_data['category']}"):
                    st.write(template_data['description'])
                    st.code(template_data['prompt'])
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        if st.button(f"Add to Tester", key=f"tester_{template_id}"):
                            st.session_state.model_tester_prompt = template_data['prompt']
                            st.session_state.current_page = "🧪 Model Tester"
                            st.session_state.template_added_to = "tester"  # More specific flag
                            st.rerun()
                    with col2:
                        if st.button(f"Add to Comparison", key=f"compare_{template_id}"):
                            st.session_state.comparison_prompt = template_data['prompt']
                            st.session_state.current_page = "🔬 Model Comparison Lab"
                            st.session_state.template_added_to = "comparison"  # More specific flag
                            st.rerun()
                    with col3:
                        if st.button(f"Delete", key=f"delete_mt_{template_id}"):
                            st.session_state.template_library.delete_template(template_id)
                            st.success(f"Template deleted")
                            st.rerun()

        # Add template form
        with st.expander("Add New Model Testing Template"):
            with st.form("add_model_template"):
                name = st.text_input("Template Name")
                category = st.selectbox("Category", ["general", "domain", "task"])
                prompt = st.text_area("Prompt Template")
                description = st.text_area("Description")
                
                if st.form_submit_button("Add Template"):
                    if name and prompt:
                        template_data = {
                            "id": str(uuid.uuid4()),
                            "name": name,
                            "category": category,
                            "prompt": prompt,
                            "description": description
                        }
                        st.session_state.template_library.add_custom_template(
                            template_data['id'], template_data
                        )
                        st.success("Template added!")
                        st.rerun()

def show_model_comparison_lab():
    """Direct model comparison interface"""
    st.header("🔬 Model Comparison Lab")
    st.markdown("Compare responses from different models using the same prompt")

    # Clear tester prompt if we added to comparison
    if st.session_state.get('template_added_to') == 'comparison':
        st.session_state.model_tester_prompt = ''

    # Prompt Input
    st.subheader("Prompt to Compare")
    if st.session_state.get('comparison_prompt'):
        st.success("Template added")
        
    prompt = st.text_area(
        "Enter or select a prompt to compare across models:",
        height=100,
        value=st.session_state.get('comparison_prompt', '')
    )

    st.subheader("Model Selection")
    # Combine available models from all managers
    available_models = []
    if 'openai_manager' in st.session_state:
        available_models.extend(st.session_state.openai_manager.available_models)
    if 'gemini_manager' in st.session_state:
        available_models.extend(st.session_state.gemini_manager.available_models)
    
    selected_models = st.multiselect(
        "Select models to compare (choose 2 or more)",
        available_models,
        default=available_models[:2] if len(available_models) > 1 else []
    )
    
    # Shared parameters
    col1, col2 = st.columns(2)
    with col1:
        temperature = st.slider("Temperature", 0.0, 2.0, 0.7)
    with col2:
        max_tokens = st.slider("Max Tokens", 100, 4000, 1000)
    
    compare_button = st.button("Compare Models", type="primary")
    if not compare_button:
        return
        
    if not prompt:
        st.warning("Please enter a prompt to compare")
        return
        
    if len(selected_models) < 2:
        st.warning("Please select at least 2 models to compare")
        return

    with st.spinner("Generating comparisons..."):
        # Process with Model A
        results = []
        for model in selected_models:
            with st.spinner(f"Generating response from {model}..."):
                try:
                    # Use appropriate manager based on model
                    if model.startswith('gpt'):
                        manager = st.session_state.openai_manager
                    elif model.startswith('gemini'):
                        manager = st.session_state.gemini_manager
                    else:
                        manager = st.session_state.hf_manager
                    
                    response = manager.execute_prompt(
                        prompt,
                        model=model,
                        temperature=temperature,
                        max_tokens=max_tokens
                    )
                    results.append({
                        'model': model,
                        'response': response,
                        'length': len(response),
                        'word_count': len(response.split()),
                        'avg_word_length': round(len(response) / len(response.split()), 2) if response else 0
                    })
                except Exception as e:
                    st.error(f"Error generating response from {model}: {str(e)}")
                    results.append({
                        'model': model,
                        'response': f"Error: {str(e)}",
                        'length': 0,
                        'word_count': 0,
                        'avg_word_length': 0
                    })
        
        # Display Results
        st.subheader("Responses")
        cols = st.columns(len(selected_models))
        for i, result in enumerate(results):
            with cols[i]:
                st.subheader(f"{result['model']}")
                st.text_area("Output", result['response'], height=300, disabled=True, key=f"output_{i}")
        
        # Comparison Metrics
        st.subheader("Comparison Metrics")
        metrics = st.columns(3)
        
        with metrics[0]:
            st.write("**Response Length**")
            for result in results:
                st.metric(result['model'], result['length'])
        
        with metrics[1]:
            st.write("**Word Count**")
            for result in results:
                st.metric(result['model'], result['word_count'])
        
        with metrics[2]:
            st.write("**Avg Word Length**")
            for result in results:
                st.metric(result['model'], result['avg_word_length'])

def show_model_tester():
    """Model testing interface"""
    st.header("🧪 Model Tester")
    
    # Initialize session state if needed
    if 'model_tester_prompt' not in st.session_state:
        st.session_state.model_tester_prompt = ''
    
    # Clear comparison prompt if we added to tester
    if st.session_state.get('template_added_to') == 'tester':
        st.session_state.comparison_prompt = ''
    
    # Input section
    st.subheader("Input")
    prompt = st.text_area(
        "Enter your prompt:",
        value=st.session_state.get('model_tester_prompt', ''),
        key='model_tester_text_area'
    )
    
    col1, col2, col3 = st.columns(3)
    with col1:
        # Combine available models from all managers
        available_models = []
        if 'openai_manager' in st.session_state:
            available_models.extend(st.session_state.openai_manager.available_models)
        if 'gemini_manager' in st.session_state:
            available_models.extend(st.session_state.gemini_manager.available_models)
        
        model = st.selectbox("Model", available_models)
    with col2:
        temperature = st.slider("Temperature", 0.0, 2.0, 0.7)
    with col3:
        max_tokens = st.slider("Max Tokens", 100, 4000, 1000)
    
    if st.button("Test") and prompt:
        with st.spinner("Generating response..."):
            # Use appropriate manager based on model
            if model.startswith('gpt'):
                manager = st.session_state.openai_manager
            elif model.startswith('gemini'):
                manager = st.session_state.gemini_manager
            else:
                manager = st.session_state.hf_manager
            
            response = manager.execute_prompt(
                prompt,
                model,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            st.subheader("Response")
            st.write(response)
def show_collaboration():
    """Collaboration interface with team features, comments, history and tagging"""
    st.header("👥 Collaboration")
    
    if not hasattr(st.session_state, 'db_manager'):
        st.warning("Database not initialized - please restart the application")
        return
        
        
    tab1, tab2, tab3, tab4 = st.tabs([
        "👥 Teams",
        "💬 Comments",
        "🕒 History",
        "🏷️ Cloning"
    ])
    
    with tab1:
        st.subheader("Team Management")
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("### Create New Team")
            team_name = st.text_input("Team Name")
            if st.button("Create Team"):
                if team_name:
                    team_id = st.session_state.db_manager.create_team(team_name, st.session_state.current_user_id)
                    st.success(f"Team '{team_name}' created!")
        
        with col2:
            st.write("### Invite Members")
            email = st.text_input("Member Email")
            role = st.selectbox("Role", ["member"])
            if st.button("Send Invite"):
                if email:
                    from mail_service_smtp import SMTPMailer
                    mailer = SMTPMailer()
                    # Create invitation in database
                    token = st.session_state.db_manager.create_invitation(
                        team_name,  # team_id
                        team_name,  # team_name
                        email,
                        role
                    )
                    if token:
                        accept_url = f"http://localhost:8000/accept-invite?token={token}"
                        if mailer.send_invitation(email, team_name, accept_url):
                            st.success(f"Invite sent to {email}")
                        else:
                            st.error("Failed to send invitation email. Check SMTP settings.")
                    else:
                        st.error("Failed to create invitation in database")
    
    with tab2:
        st.subheader("Comments")
        if st.session_state.current_workflow_id:
            comments = st.session_state.db_manager.get_comments("workflow", st.session_state.current_workflow_id)
            for comment in comments:
                st.write(f"**{comment['user_id']}**: {comment['content']}")

            new_comment = st.text_area("Add Comment")
            if st.button("Post Comment"):
                if new_comment:
                    st.session_state.db_manager.add_comment(
                        "workflow",
                        st.session_state.current_workflow_id,
                        st.session_state.current_user_id,
                        new_comment
                    )
                    st.session_state.db_manager.add_history(
                        action="add_comment",
                        entity_type="workflow",
                        entity_id=st.session_state.current_workflow_id,
                        user_id=st.session_state.current_user_id,
                        details={"comment": new_comment}
                    )
                    st.rerun()
    
    with tab3:
        st.subheader("History")
        if st.session_state.current_workflow_id:
            history = st.session_state.db_manager.get_history("workflow", st.session_state.current_workflow_id)
            for entry in history:
                st.write(f"{entry['timestamp']} - {entry['user_id']} {entry['action']} {entry['entity_type']}")
        else:
            st.info("Select a workflow to view its history.")
    
    with tab4:
        st.subheader("Clone Workflow")
        if st.session_state.current_workflow_id:
            new_name = st.text_input("New Workflow Name")
            if st.button("Clone Workflow"):
                workflow = st.session_state.db_manager.get_workflow(st.session_state.current_workflow_id)
                new_workflow = st.session_state.db_manager.create_workflow(
                    new_name or f"Copy of {workflow.name}",
                    workflow.description,
                    workflow.nodes
                )
                st.session_state.db_manager.add_history(
                    action="clone_workflow",
                    entity_type="workflow",
                    entity_id=new_workflow['id'],
                    user_id=st.session_state.current_user_id,
                    details={
                        "original_id": st.session_state.current_workflow_id,
                        "new_name": new_workflow['name'],
                        "description": new_workflow['description']
                    }
                )
                st.success(f"Workflow cloned as '{new_workflow['name']}'")

def show_export_deploy():
    """Export and deployment interface"""
    st.header("📤 Export & Deploy")
    
    if st.session_state.current_workflow_id:
        st.subheader("Export Options")
        export_format = st.selectbox("Export Format", ["Python Script", "JSON Configuration", "FastAPI Endpoint"])
        
        if st.button("Generate Export"):
            try:
                workflow = st.session_state.workflow_engine
                if export_format == "Python Script":
                    export_content = workflow.export_as_python(st.session_state.current_workflow_id)
                    st.download_button(
                        label="Download Python Script",
                        data=export_content,
                        file_name="workflow_export.py",
                        mime="text/python"
                    )
                elif export_format == "JSON Configuration":
                    export_content = workflow.export_as_json(st.session_state.current_workflow_id)
                    st.download_button(
                        label="Download JSON",
                        data=json.dumps(export_content, indent=2),
                        file_name="workflow_config.json",
                        mime="application/json"
                    )
                elif export_format == "FastAPI Endpoint":
                    export_content = workflow.generate_api_endpoint(st.session_state.current_workflow_id)
                    st.download_button(
                        label="Download FastAPI Code",
                        data=export_content,
                        file_name="fastapi_endpoint.py",
                        mime="text/python"
                    )
                st.code(export_content, language="python" if export_format != "JSON Configuration" else "json")
            except Exception as e:
                st.error(f"Export failed: {str(e)}")
    else:
        st.warning("Please select a workflow to export")

if __name__ == "__main__":
    main()