from sqlalchemy import Column, Integer, String, DateTime, Float, Text, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from ..database import Base

class Detection(Base):
    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, index=True)
    object_type = Column(String, nullable=False)  # person, vehicle, etc.
    confidence = Column(Float)  # Confidence score between 0 and 1
    camera_id = Column(Integer, ForeignKey("cameras.id"))
    bounding_box = Column(Text)  # JSON string representing the bounding box
    snapshot_path = Column(String)  # Path to saved snapshot
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    camera = relationship("Camera", back_populates="detections")

    def __repr__(self):
        return f"<Detection(id={self.id}, object_type='{self.object_type}', confidence={self.confidence})>"

# Add back_populates to Camera model
from .camera import Camera
Camera.detections = relationship("Detection", back_populates="camera")