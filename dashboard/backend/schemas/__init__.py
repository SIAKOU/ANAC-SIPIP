# Export all schemas for convenient imports
from .user import User, UserCreate, UserUpdate, UserInDB, UserBase, Token, TokenData, UserLogin
from .camera import Camera, CameraCreate, CameraUpdate
from .alert import Alert, AlertCreate, AlertUpdate
from .detection import Detection, DetectionCreate
from .parking import ParkingZone, ParkingZoneCreate, ParkingZoneUpdate, ParkingEvent, ParkingEventCreate

# For backward compatibility
user = User
camera = Camera
alert = Alert
detection = Detection
parking = ParkingZone