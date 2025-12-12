# Icon Management System

This directory contains a centralized icon management system for the application using Material-UI icons.

## Purpose

Instead of importing icons individually in each component, we've created a centralized import system that:

1. Reduces repetitive import statements across components
2. Provides a single place to manage all icon dependencies
3. Makes it easier to swap icons across the entire application
4. Improves code maintainability

## Usage

Instead of importing icons directly from `@mui/icons-material`, import them from this centralized file:

```javascript
// Old way - Multiple import statements
import { Dashboard } from '@mui/icons-material';
import { Videocam } from '@mui/icons-material';
import { Warning } from '@mui/icons-material';

// New way - Single import statement
import { Dashboard, Videocam, Warning } from '../icons';
```

## Organization

Icons are organized into two main groups:

1. **Commonly Used Icons**: Basic icons used throughout the application
2. **Specialized Icons**: Category-specific icons for specialized components

## Benefits

- **Consistency**: All icons are imported from a single source
- **Maintainability**: Easy to update icons across the entire application
- **Performance**: Potentially reduces bundle size by avoiding duplicate imports
- **Developer Experience**: Simplified import statements

## Adding New Icons

To add new icons to the system:

1. Import the icon from `@mui/icons-material` in the appropriate section
2. Export it in the corresponding export block
3. Use it in your components by importing from this file

## Example Implementation

```javascript
// In your component file
import { Dashboard, Videocam, Warning } from '../icons';

const MyComponent = () => {
  return (
    <div>
      <Dashboard />
      <Videocam />
      <Warning />
    </div>
  );
};

export default MyComponent;
```