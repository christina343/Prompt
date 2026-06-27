from typing import Dict, List, Optional, Union
from sqlalchemy import create_engine, Column, String, JSON, DateTime, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import SQLAlchemyError, IntegrityError, OperationalError
import logging
import uuid
from datetime import datetime, timedelta
from config import Config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create base class for declarative models
Base = declarative_base()

class Team(Base):
    __tablename__ = 'teams'
    
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=func.now())
    owner_id = Column(String, nullable=False)

class TeamMember(Base):
    __tablename__ = 'team_members'
    
    id = Column(String, primary_key=True)
    team_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    role = Column(String, nullable=False)  # 'owner', 'admin', 'member'
    joined_at = Column(DateTime, default=func.now())

class Comment(Base):
    __tablename__ = 'comments'
    
    id = Column(String, primary_key=True)
    content = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    entity_type = Column(String, nullable=False)  # 'workflow', 'node', 'template'
    entity_id = Column(String, nullable=False)
    created_at = Column(DateTime, default=func.now())

class History(Base):
    __tablename__ = 'history'
    
    id = Column(String, primary_key=True)
    action = Column(String, nullable=False)  # 'create', 'update', 'delete'
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)
    user_id = Column(String, nullable=False)
    timestamp = Column(DateTime, default=func.now())
    details = Column(JSON)

class Tag(Base):
    __tablename__ = 'tags'
    
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    color = Column(String)

class Invitation(Base):
    __tablename__ = 'invitations'
    
    id = Column(String, primary_key=True)
    team_id = Column(String, nullable=False)
    team_name = Column(String, nullable=False)
    email = Column(String, nullable=False)
    role = Column(String, nullable=False)  # 'admin', 'member'
    token = Column(String, nullable=False)  # Unique token for acceptance
    created_at = Column(DateTime, default=func.now())
    expires_at = Column(DateTime)

class EntityTag(Base):
    __tablename__ = 'entity_tags'
    
    id = Column(String, primary_key=True)
    tag_id = Column(String, nullable=False)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)

class Workflow(Base):
    __tablename__ = 'workflows'

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(String)
    nodes = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    team_id = Column(String)  # Nullable for personal workflows

class Template(Base):
    __tablename__ = 'templates'

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    description = Column(String)
    content = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

class DatabaseManager:
    def add_comment(self, entity_type: str, entity_id: str, user_id: str, content: str) -> dict:
        """Add a comment to an entity"""
        try:
            session = self.Session()
            try:
                comment = Comment(
                    id=str(uuid.uuid4()),
                    entity_type=entity_type,
                    entity_id=entity_id,
                    user_id=user_id,
                    content=content,
                    created_at=datetime.utcnow()
                )
                session.add(comment)
                session.commit()
                logger.info(f"Comment added to {entity_type} {entity_id} by {user_id}")
                return {
                    'id': comment.id,
                    'entity_type': comment.entity_type,
                    'entity_id': comment.entity_id,
                    'user_id': comment.user_id,
                    'content': comment.content,
                    'created_at': comment.created_at
                }
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error adding comment: {e}")
            raise
    def __init__(self):
        try:
            self.engine = create_engine(
                Config.get_database_url(),
                poolclass=QueuePool,
                pool_size=5,
                max_overflow=10,
                pool_timeout=30,
                pool_recycle=1800
            )
            self.Session = sessionmaker(bind=self.engine)
            logger.info("Database connection established successfully")
        except OperationalError as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error during database initialization: {e}")
            raise

    def init_db(self, user_id: str = None):
        """Initialize database schema and create default team for user if provided."""
        Base.metadata.create_all(self.engine)
        logger.info("Database tables initialized.")
        
        if user_id:
            # Create default team for the user if none exists
            session = self.Session()
            try:
                existing_team = session.query(Team).filter(Team.owner_id == user_id).first()
                if not existing_team:
                    default_team = Team(
                        id=str(uuid.uuid4()),
                        name=f"{user_id}'s Team",
                        owner_id=user_id
                    )
                    session.add(default_team)
                    session.commit()
                    logger.info(f"Created default team for user {user_id}")
            except Exception as e:
                session.rollback()
                logger.error(f"Error creating default team: {e}")
                raise
            finally:
                session.close()

    def _validate_workflow_data(self, name: str, description: str, nodes: List[Dict]) -> None:
        """Validate workflow data before database operations"""
        if not name or not isinstance(name, str):
            raise ValueError("Name must be a non-empty string")
        if description is not None and not isinstance(description, str):
            raise ValueError("Description must be a string")
        if not isinstance(nodes, list):
            raise ValueError("Nodes must be a list")
        if nodes:  # Only validate if nodes list is not empty
            for node in nodes:
                if not isinstance(node, dict) or 'id' not in node or 'prompt' not in node:
                    raise ValueError("Each node must be a dictionary with 'id' and 'prompt' fields")

    def _validate_template_data(self, name: str, description: str, content: Dict) -> None:
        """Validate template data before database operations"""
        if not name or not isinstance(name, str):
            raise ValueError("Name must be a non-empty string")
        if description is not None and not isinstance(description, str):
            raise ValueError("Description must be a string")
        if not content or not isinstance(content, dict):
            raise ValueError("Content must be a non-empty dictionary")

    def create_team(self, name: str, owner_id: str) -> Optional[Team]:
        """Create a new team"""
        try:
            session = self.Session()
            try:
                team = Team(
                    id=str(uuid.uuid4()),
                    name=name,
                    owner_id=owner_id
                )
                session.add(team)
                session.commit()
                logger.info(f"Created team: {name}")
                return team
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Error creating team: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error creating team: {e}")
            raise

    def create_workflow(self, name: str, description: str, nodes: List[Dict]) -> Optional[dict]:
        """Create a new workflow with validation"""
        try:
            self._validate_workflow_data(name, description, nodes)
            session = self.Session()
            try:
                workflow = Workflow(
                    id=str(uuid.uuid4()),
                    name=name,
                    description=description,
                    nodes=nodes
                )
                session.add(workflow)
                session.commit()
                logger.info(f"Successfully created workflow: {name}")
                # Return a dictionary with workflow details
                return {
                    'id': workflow.id,
                    'name': workflow.name,
                    'description': workflow.description,
                    'nodes': workflow.nodes
                }
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Integrity error creating workflow: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error creating workflow: {e}")
            raise

    def update_workflow(self, workflow_id: str, name: str = None, 
                       description: str = None, nodes: List[Dict] = None) -> Optional[Workflow]:
        """Update an existing workflow with validation"""
        try:
            session = self.Session()
            try:
                workflow = session.query(Workflow).filter(Workflow.id == workflow_id).first()
                if not workflow:
                    raise ValueError(f"Workflow not found: {workflow_id}")

                if name is not None:
                    if not isinstance(name, str):
                        raise ValueError("Name must be a string")
                    workflow.name = name

                if description is not None:
                    if not isinstance(description, str):
                        raise ValueError("Description must be a string")
                    workflow.description = description

                if nodes is not None:
                    if not isinstance(nodes, list):
                        raise ValueError("Nodes must be a list")
                    for node in nodes:
                        if not isinstance(node, dict) or 'id' not in node or 'prompt' not in node:
                            raise ValueError("Each node must be a dictionary with 'id' and 'prompt' fields")
                    workflow.nodes = nodes

                workflow.updated_at = datetime.utcnow()
                session.commit()
                logger.info(f"Successfully updated workflow: {workflow_id}")
                return workflow
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Integrity error updating workflow: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error updating workflow: {e}")
            raise

    def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow"""
        try:
            session = self.Session()
            try:
                workflow = session.query(Workflow).filter(Workflow.id == workflow_id).first()
                if not workflow:
                    raise ValueError(f"Workflow not found: {workflow_id}")
                session.delete(workflow)
                session.commit()
                logger.info(f"Successfully deleted workflow: {workflow_id}")
                return True
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Integrity error deleting workflow: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error deleting workflow: {e}")
            raise

    def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        """Get a workflow by ID"""
        try:
            session = self.Session()
            try:
                workflow = session.query(Workflow).filter(Workflow.id == workflow_id).first()
                if not workflow:
                    logger.warning(f"Workflow not found: {workflow_id}")
                return workflow
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error retrieving workflow: {e}")
            raise

    def get_all_workflows(self) -> List[Workflow]:
        """Get all workflows"""
        try:
            session = self.Session()
            try:
                workflows = session.query(Workflow).all()
                return workflows
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error retrieving all workflows: {e}")
            raise

    def create_template(self, name: str, description: str, content: Dict) -> Optional[Template]:
        """Create a new template with validation"""
        try:
            self._validate_template_data(name, description, content)
            session = self.Session()
            try:
                # Ensure content has an id field
                if 'id' not in content:
                    raise ValueError("Template content must contain an 'id' field")
                
                template = Template(
                    id=content['id'],  # Use the id from content
                    name=name,
                    description=description,
                    content=content
                )
                session.add(template)
                session.commit()
                logger.info(f"Successfully created template: {name}")
                return template
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Integrity error creating template: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error creating template: {e}")
            raise

    def update_template(self, template_id: str, name: str = None, 
                       description: str = None, content: Dict = None) -> Optional[Template]:
        """Update an existing template with validation"""
        try:
            session = self.Session()
            try:
                template = session.query(Template).filter(Template.id == template_id).first()
                if not template:
                    raise ValueError(f"Template not found: {template_id}")

                if name is not None:
                    if not isinstance(name, str):
                        raise ValueError("Name must be a string")
                    template.name = name

                if description is not None:
                    if not isinstance(description, str):
                        raise ValueError("Description must be a string")
                    template.description = description

                if content is not None:
                    if not isinstance(content, dict):
                        raise ValueError("Content must be a dictionary")
                    template.content = content

                template.updated_at = datetime.utcnow()
                session.commit()
                logger.info(f"Successfully updated template: {template_id}")
                return template
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Integrity error updating template: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error updating template: {e}")
            raise

    def delete_template(self, template_id: str) -> bool:
        """Delete a template"""
        try:
            session = self.Session()
            try:
                template = session.query(Template).filter(Template.id == template_id).first()
                if not template:
                    raise ValueError(f"Template not found: {template_id}")
                session.delete(template)
                session.commit()
                logger.info(f"Successfully deleted template: {template_id}")
                return True
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Integrity error deleting template: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error deleting template: {e}")
            raise

    def get_history(self, entity_type: str = None, entity_id: str = None, limit: int = 50) -> List[Dict]:
        """Get recent history entries, optionally filtered by entity_type and entity_id"""
        try:
            session = self.Session()
            try:
                query = session.query(History)
                if entity_type:
                    query = query.filter(History.entity_type == entity_type)
                if entity_id:
                    query = query.filter(History.entity_id == entity_id)
                history = query.order_by(History.timestamp.desc()).limit(limit).all()
                return [{
                    'id': h.id,
                    'action': h.action,
                    'entity_type': h.entity_type,
                    'entity_id': h.entity_id,
                    'user_id': h.user_id,
                    'timestamp': h.timestamp,
                    'details': h.details
                } for h in history]
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error retrieving history: {e}")
            raise []

    def get_comments(self, entity_type: str, entity_id: str) -> List[Dict]:
        """Get comments for an entity"""
        try:
            session = self.Session()
            try:
                comments = session.query(Comment).filter(
                    Comment.entity_type == entity_type,
                    Comment.entity_id == entity_id
                ).order_by(Comment.created_at.desc()).all()
                return [{
                    'id': c.id,
                    'content': c.content,
                    'user_id': c.user_id,
                    'created_at': c.created_at
                } for c in comments]
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error retrieving comments: {e}")
            raise []

    def get_template(self, template_id: str) -> Optional[Template]:
        """Get a template by ID"""
        try:
            session = self.Session()
            try:
                template = session.query(Template).filter(Template.id == template_id).first()
                if not template:
                    logger.warning(f"Template not found: {template_id}")
                return template
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error retrieving template: {e}")
            raise

    def get_all_templates(self) -> List[Template]:
        """Get all templates"""
        try:
            session = self.Session()
            try:
                templates = session.query(Template).all()
                return templates
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error retrieving all templates: {e}")
            raise

    def create_invitation(self, team_id: str, team_name: str, email: str, role: str) -> Optional[str]:
        """Create a new team invitation"""
        try:
            session = self.Session()
            try:
                # Generate unique token
                token = str(uuid.uuid4())
                invitation = Invitation(
                    id=str(uuid.uuid4()),
                    team_id=team_id,
                    team_name=team_name,
                    email=email,
                    role=role,
                    token=token,
                    expires_at=datetime.utcnow() + timedelta(days=7)  # Expires in 7 days
                )
                session.add(invitation)
                session.commit()
                logger.info(f"Created invitation for {email} to team {team_id}")
                return token
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Error creating invitation: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error creating invitation: {e}")
            raise

    def accept_invitation(self, token: str, user_id: str) -> bool:
        """Accept an invitation and add user to team"""
        try:
            session = self.Session()
            try:
                # Find and validate invitation
                invitation = session.query(Invitation).filter(
                    Invitation.token == token,
                    Invitation.expires_at > datetime.utcnow()
                ).first()
                
                if not invitation:
                    logger.warning(f"Invalid or expired invitation token: {token}")
                    return False
                
                # Add user to team
                team_member = TeamMember(
                    id=str(uuid.uuid4()),
                    team_id=invitation.team_id,
                    user_id=user_id,
                    role=invitation.role
                )
                session.add(team_member)
                
                # Delete the used invitation
                session.delete(invitation)
                
                session.commit()
                logger.info(f"User {user_id} joined team {invitation.team_id}")
                return True
            except IntegrityError as e:
                session.rollback()
                logger.error(f"Error accepting invitation: {e}")
                raise
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error accepting invitation: {e}")
            raise

    def get_invitation(self, token: str) -> Optional[Dict]:
        """Get invitation details by token"""
        try:
            session = self.Session()
            try:
                invitation = session.query(Invitation).filter(
                    Invitation.token == token,
                    Invitation.expires_at > datetime.utcnow()
                ).first()
                
                if not invitation:
                    return None
                    
                return {
                    'id': invitation.id,
                    'team_id': invitation.team_id,
                    'email': invitation.email,
                    'role': invitation.role,
                    'expires_at': invitation.expires_at
                }
            finally:
                session.close()
        except Exception as e:
            logger.error(f"Error getting invitation: {e}")
            raise

    def add_history(self, user_id: str, action: str, entity_type: str, entity_id: str, details: str = "") -> bool:
        """Add an entry to the history table"""
        from datetime import datetime
        session = self.Session()
        try:
            history_entry = History(
                user_id=user_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                details=details,
                timestamp=datetime.utcnow()
            )
            session.add(history_entry)
            session.commit()
            return True
        except Exception as e:
            print(f"Error adding history: {e}")
            session.rollback()
            return False
        finally:
            session.close()