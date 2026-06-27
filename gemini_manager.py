import google.generativeai as genai
from typing import Dict, List, Optional
import json
import time
import logging
from tenacity import retry, stop_after_attempt, wait_exponential
from config import Config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GeminiManager:
    def __init__(self, api_key: str, default_model: str = None):
        try:
            genai.configure(api_key=api_key)
            self.default_model = "gemini-1.5-flash"
            self.available_models = [
                "gemini-1.5-flash" 
            ]
            logger.info("Gemini client initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {e}")
            raise
    
    @retry(stop=stop_after_attempt(3),
           wait=wait_exponential(multiplier=1, min=4, max=10))
    def execute_prompt(self, prompt: str, model: str = None, 
                      temperature: float = 0.7, max_tokens: int = 1000,
                      stop_sequences: List[str] = None) -> Optional[str]:
        """Execute a single prompt with Gemini with retry logic"""
        try:
            # Input validation
            if not prompt:
                raise ValueError("Prompt cannot be empty")
            if temperature < 0 or temperature > 1:
                raise ValueError("Temperature must be between 0 and 1")
            if max_tokens < 1:
                raise ValueError("max_tokens must be positive")

            # Use the provided model or fall back to the default model
            model_to_use = model or self.default_model
            # Check both short name and full resource name formats
            if (model_to_use not in self.available_models and
                f"models/{model_to_use}" not in self.available_models):
                logger.warning(f"Model {model_to_use} not in available models list")
                model_to_use = self.default_model
            
            logger.info(f"Executing prompt with model {model_to_use}")
            # Initialize with just the model name
            model = genai.GenerativeModel(model_to_use.split('/')[-1])
            response = model.generate_content(
                prompt,
                generation_config={
                    "temperature": temperature,
                    "max_output_tokens": max_tokens,
                    "stop_sequences": stop_sequences
                }
            )
            
            result = response.text
            logger.info("Successfully executed prompt")
            return result

        except Exception as e:
            logger.error(f"Error executing prompt: {e}")
            if "quota" in str(e).lower():
                return "Error: API quota exceeded - please check your billing/usage"
            elif "not found" in str(e).lower():
                return f"Error: Model not available - {model_to_use}"
            return f"Error: {str(e)}"
    
    def execute_workflow(self, workflow_nodes: List[Dict], input_data: str) -> Dict:
        """Execute a complete workflow chain"""
        if not workflow_nodes:
            logger.error("Cannot execute empty workflow")
            return {'error': 'No nodes in workflow'}
            
        if not input_data or not isinstance(input_data, str):
            logger.error(f"Invalid input data: {input_data}")
            return {'error': 'Invalid input data - must be non-empty string'}

        results = {}
        current_input = input_data
        
        for node in workflow_nodes:
            try:
                node_id = node.get('id')
                if not node_id:
                    raise ValueError("Node ID is required")

                prompt_template = node.get('prompt')
                if not prompt_template:
                    raise ValueError(f"Prompt template is required for node {node_id}")
                
                # Replace variables in prompt template with validation
                logger.info(f"Node {node_id} input: {current_input}")
                try:
                    if '{input}' not in prompt_template:
                        raise ValueError(f"Prompt template missing {{input}} variable in node {node_id}")
                    formatted_prompt = prompt_template.replace('{input}', current_input)
                    logger.info(f"Node {node_id} formatted prompt: {formatted_prompt}")
                except Exception as e:
                    error_message = f"Template processing error in node {node_id}: {str(e)}"
                    logger.error(error_message)
                    results[node_id] = {
                        'input': current_input,
                        'prompt': prompt_template,
                        'output': error_message,
                        'status': 'error'
                    }
                    return results
                
                # Execute the prompt with retry logic
                result = self.execute_prompt(
                    formatted_prompt,
                    model=node.get('model', self.default_model),
                    temperature=node.get('temperature', 0.7),
                    max_tokens=node.get('max_tokens', 1000)
                )
                
                if result and not result.startswith("Error:"):
                    results[node_id] = {
                        'input': current_input,
                        'prompt': formatted_prompt,
                        'output': result,
                        'status': 'success'
                    }
                    # Use output as input for next node
                    current_input = result
                else:
                    results[node_id] = {
                        'input': current_input,
                        'prompt': formatted_prompt,
                        'output': result,
                        'status': 'error'
                    }
                    logger.error(f"Node {node_id} execution failed: {result}")
                    break

            except Exception as e:
                error_message = f"Error executing node {node_id}: {str(e)}"
                logger.error(error_message)
                results[node_id] = {
                    'input': current_input,
                    'prompt': formatted_prompt if 'formatted_prompt' in locals() else None,
                    'output': error_message,
                    'status': 'error'
                }
                break
        
        return results