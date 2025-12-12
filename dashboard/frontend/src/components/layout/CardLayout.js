import React from 'react';
import { Card, CardContent, Typography, CardActions, Box } from '@mui/material';

const CardLayout = ({ title, subtitle, actions, children, sx, ...props }) => {
  return (
    <Card 
      {...props} 
      sx={{
        borderRadius: 2,
        boxShadow: 3,
        overflow: 'hidden',
        ...sx
      }}
    >
      {(title || subtitle) && (
        <CardContent sx={{ pb: 1 }}>
          {title && (
            <Typography 
              variant="h6" 
              component="h3" 
              gutterBottom
              sx={{ fontWeight: 600 }}
            >
              {title}
            </Typography>
          )}
          {subtitle && (
            <Typography 
              variant="body2" 
              color="text.secondary"
              sx={{ mb: 0 }}
            >
              {subtitle}
            </Typography>
          )}
        </CardContent>
      )}

      <CardContent sx={{ pt: title || subtitle ? 1 : 2 }}>
        {children}
      </CardContent>

      {actions && (
        <CardActions sx={{ pt: 0, px: 2 }}>
          <Box sx={{ width: '100%', display: 'flex', justifyContent: 'flex-end' }}>
            {actions}
          </Box>
        </CardActions>
      )}
    </Card>
  );
};

export default CardLayout;
